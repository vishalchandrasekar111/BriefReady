"""Replay explicitly attributed answers against server-derived decisions."""

import re
from datetime import date, datetime
from hashlib import sha256

from .clarification import _GATE_RULES, _confirmed, _kind, _normalise
from .critical_gate import _conflicting_owners, _matches_decision
from .deadlines import _BARE_ISO_DATE, interpret_deadline, today_ist
from .evidence import verify_requirement
from .extractor import _LIBRARY, _local_cues, analyse_request, extract_request, refresh_analysis
from .scope_details import content_assets, page_count, page_key, page_keys, page_parts


MAX_ANSWER_LENGTH = 600
MAX_CLARIFICATIONS = 20

def _today() -> date:
    return today_ist(datetime.now)


_CONTENT_OPTION = re.compile(
    r"(?:the client supplies and approves the content|"
    r"the developer drafts the content for client approval)\.?",
    re.IGNORECASE,
)
_HOSTING_OPTION = re.compile(r"the client provides an existing hosting account\.?", re.IGNORECASE)
_BOOKING_MODES = {
    "staff approval": re.compile(r"\b(?:staff|admins?)\s+(?:manually\s+)?(?:review and )?(?:approve|confirm)\b|\bmanually approved\b", re.I),
    "automatic confirmation": re.compile(r"\b(?:automatically confirmed|confirmed automatically|automatic confirmation)\b", re.I),
}
_DESIGN_SPECIFICS = re.compile(
    r"#[0-9a-f]{6}\b|\b(?:navy|teal|green|black|white|blue|cream|red|orange)\s+"
    r"(?:background|text|palette|header)\b|\b(?:serif|sans[- ]serif|monospace)\s+"
    r"(?:font|typeface|headings?)\b", re.IGNORECASE,
)
_PAYMENT_PROVIDER = re.compile(r"(?:Stripe|Razorpay|PayPal|Square)\.?", re.I)


class ClarificationError(ValueError):
    """A user-correctable error in a clarification entry."""


def _parse_recorded_on(value, current_date: date) -> str:
    if not isinstance(value, str) or not _BARE_ISO_DATE.fullmatch(value):
        raise ClarificationError("Clarification recorded_on must be a valid ISO date (YYYY-MM-DD).")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ClarificationError("Clarification recorded_on must be a valid ISO date (YYYY-MM-DD).") from None
    if parsed > current_date:
        raise ClarificationError("Clarification recorded_on date cannot be in the future.")
    return value


def _entry(value, today=_today):
    if not isinstance(value, dict):
        raise ClarificationError("Each clarification must be an object.")
    action = value.get("action")
    decision_id = value.get("decision_id")
    if not isinstance(decision_id, str) or not decision_id.strip() or len(decision_id) > 256:
        raise ClarificationError("Provide a valid clarification decision ID.")
    keys = set(value)
    if "recorded_on" in keys:
        _parse_recorded_on(value["recorded_on"], (today or _today)())
    allowed_defer = {"decision_id", "action"} | ({"recorded_on"} & keys)
    allowed_answer = {"action", "decision_id", "answer", "client_approved"} | ({"recorded_on"} & keys)
    if action == "defer" and keys == allowed_defer:
        return value.copy()
    if "supersedes" in keys:
        if value["supersedes"] is not True:
            raise ClarificationError("Explicit supersession confirmation must be true.")
        allowed_answer.add("supersedes")
    if action != "answer" or keys != allowed_answer:
        raise ClarificationError("Provide an answer with explicit client approval, or defer the decision.")
    answer = value["answer"]
    if not isinstance(answer, str) or not answer.strip() or len(answer) > MAX_ANSWER_LENGTH:
        raise ClarificationError(f"Enter a client answer of 1 to {MAX_ANSWER_LENGTH} characters.")
    if value["client_approved"] is not True:
        raise ClarificationError("Confirm that the client provided or approved the answer.")
    return value.copy()


def _target(analysis, decision_id):
    for question in analysis["clarifications"]["all_questions"]:
        if decision_id == question["decision_id"]:
            return {key: question[key] for key in (
                "decision_id", "label", "category", "requirement_kind", "requirement_ids", "can_supersede"
            )}
    # A later answer can contradict an answer recorded earlier in this session.
    for item in reversed(analysis["clarification_history"]):
        if item["entry"]["decision_id"] == decision_id and item["outcome"] in {"Confirmed", "Conflict"}:
            return item["target"]
    raise ClarificationError("This decision is not open for clarification in the current analysis.")


def _matched_answer(answer, target, related, today=_today):
    """Match one bounded answer against the selected decision's vocabulary."""
    kind = target["requirement_kind"]
    cues = _local_cues(answer)
    text = answer.strip()
    probe = text
    if kind == "deadline" and "?" not in text:
        deadline = interpret_deadline(text, (today or _today)())
        if deadline is None or deadline.reason or "negation" in cues and not text.lower().startswith("no later than "):
            return None, deadline.reason if deadline else None
        return {
            "description": text, "polarity": "inclusion", "rule_id": "deadline",
            "decision_id": "deadline", "decision_value": deadline.value, "deadline_kind": deadline.kind,
        }, None
    if not kind or "uncertainty" in cues or "vagueness" in cues or "?" in answer:
        return None, None
    if kind == "design" and _DESIGN_SPECIFICS.search(text) and "negation" not in cues:
        return {"description": text, "polarity": "inclusion"}, None
    if kind == "content" and _CONTENT_OPTION.fullmatch(text):
        return {"description": text, "polarity": "inclusion", "rule_id": "content"}, None
    if kind == "hosting" and _HOSTING_OPTION.fullmatch(text):
        return {"description": text, "polarity": "inclusion", "rule_id": "hosting"}, None
    if kind == "payment_provider" and _PAYMENT_PROVIDER.fullmatch(text):
        return {"description": text, "polarity": "inclusion", "rule_id": "payment_provider",
                "decision_value": text.rstrip(".")}, None
    if kind == "pages" and "negation" not in cues:
        parts = page_parts(text)
        if parts:
            if len(set(map(page_key, parts))) != len(parts):
                return None, "Duplicate page names were provided; list each distinct page once."
            return {"description": ", ".join(parts), "polarity": "inclusion", "rule_id": "pages"}, None
    modes = [mode for mode, pattern in _BOOKING_MODES.items() if pattern.search(text)] if kind == "booking_workflow" else []
    if len(modes) > 1:
        return None, None
    if modes and "negation" not in cues and re.search(r"\b(?:bookings?|reservations?)\b", text, re.I):
        return {"description": text, "polarity": "inclusion", "rule_id": "booking_workflow", "decision_value": modes[0]}, None

    matches = [row for row in extract_request(probe)["requirements"] if _kind(row) == kind and row["status"] != "Missing"]
    if kind == "features":
        feature_ids = {
            row["decision_id"] for row in related
            if row.get("decision_id", "").startswith("feature:")
        }
        if target["decision_id"].startswith("feature:"):
            feature_ids.add(target["decision_id"])
        if feature_ids:
            matches = [row for row in matches if row.get("decision_id") in feature_ids]
    if not matches or not all(_confirmed(row) for row in matches):
        return None, None
    if kind == "pages" and any(page_count(row["description"]) is not None for row in matches):
        return None, None
    if len({row["polarity"] for row in matches}) != 1:
        return None, None
    descriptions = list(dict.fromkeys(row["description"] for row in matches))
    if len(descriptions) > 1 and kind not in {"pages", "deliverables"}:
        return None, None
    first = matches[0]
    return {
        **{key: first[key] for key in ("rule_id", "project_type", "decision_id", "decision_value", "polarity", "delegated") if key in first},
        "description": ", ".join(descriptions),
    }, None


def _related_rows(rows, target):
    kind = target["requirement_kind"]
    key = target["decision_id"]
    if key in _GATE_RULES:
        return [row for row in rows if _matches_decision(row, key, kind)]
    return [
        row for row in rows
        if _kind(row) == kind and (row["id"] in target["requirement_ids"] or row.get("clarification_decision_id") == key)
    ]


def _same_feature(row, candidate, kind):
    return kind != "features" or row.get("decision_id") == candidate.get("decision_id")


def _same_component(row, candidate, kind):
    if kind == "content":
        return content_assets(row["description"]) <= content_assets(candidate["description"])
    if kind == "pages":
        existing = page_keys(row["description"])
        chosen = page_keys(candidate["description"])
        count = page_count(row["description"])
        return bool(chosen) and (
            (bool(existing) and existing <= chosen) or count == len(chosen)
            or count is not None and row["status"] == "Unclear" and len(chosen) > 1
        )
    if kind == "payment_provider":
        return row["polarity"] == candidate["polarity"]
    if kind == "deliverables":
        existing = set(_normalise(row["description"]).split(", "))
        selected = set(_normalise(candidate["description"]).split(", "))
        return existing <= selected
    return _same_feature(row, candidate, kind)


def _contradicts(row, candidate, kind):
    if not _same_feature(row, candidate, kind):
        return False
    if row.get("conflicting") or "both an inclusion and an exclusion" in row.get("reason", ""):
        return True
    if not _confirmed(row):
        return False
    if kind == "pages":
        chosen = page_keys(candidate["description"])
        existing = page_keys(row["description"])
        count = page_count(row["description"])
        if chosen and count is not None and candidate["polarity"] == "inclusion":
            return len(chosen) > 1 and len(chosen) != count
        if row["polarity"] != candidate["polarity"]:
            return bool(chosen & existing)
    if kind == "content":
        return _conflicting_owners([row, candidate], _GATE_RULES["content_responsibility"])
    old = _normalise(row.get("decision_value") or row["description"])
    new = _normalise(candidate.get("decision_value") or candidate["description"])
    if kind == "objective" and row["polarity"] == candidate["polarity"]:
        return row.get("project_type") != candidate.get("project_type")
    if row["polarity"] != candidate["polarity"]:
        return old == new or kind in {"features", "deadline", "budget", "booking_workflow"}
    compare_values = kind in {"deadline", "budget", "booking_workflow", "payment_provider"}
    return old != new and (compare_values or bool(row.get("client_confirmation")) and kind != "features")


def _snapshot(row):
    fields = ("id", "description", "status", "polarity", "source_id", "quotation", "start",
              "end", "evidence_verification", "client_confirmation")
    return {key: row[key] for key in fields if key in row}


def _update_rows(rows, target, candidate):
    kind = target["requirement_kind"]
    related = _related_rows(rows, target)
    conflicts = [row for row in related if _contradicts(row, candidate, kind)]
    if conflicts:
        conflict_ids = {row["id"] for row in conflicts}
        conflicting_keys = {row["decision_id"] for row in conflicts if row.get("decision_id")}
        conflict_ids.update(row["id"] for row in related if row.get("decision_id") in conflicting_keys)
        return [
            {**row, "status": "Unclear", "classification_status": "Unclear", "conflicting": True,
             "reason": "Recorded client answers contradict an existing requirement; review both sources."}
            if row["id"] in conflict_ids else row for row in rows
        ], conflict_ids

    replacements = [
        row for row in related if (
            _same_component(row, candidate, kind)
            or row["status"] == "Missing" and candidate["polarity"] == "inclusion"
        ) and (
            row["status"] != "Confirmed"
            or kind == "pages" and candidate["polarity"] == row["polarity"] and page_count(row["description"]) is not None
            or row.get("clarification_decision_id") == target["decision_id"]
            or kind == "objective" and row.get("project_type") == candidate.get("project_type")
            or _normalise(row["description"]) == _normalise(candidate["description"])
            and row["polarity"] == candidate["polarity"]
        )
    ]
    if not replacements:
        return [*rows, candidate], set()
    # Page lists and asset assignments can explicitly cover several earlier rows.
    if kind in {"features", "deliverables"}:
        replacements = replacements[:1]
    primary = replacements[0]
    replaced_ids = {row["id"] for row in replacements}
    candidate["id"] = primary["id"]
    candidate["previous_evidence"] = [
        proof for row in replacements for proof in (*row.get("previous_evidence", []), _snapshot(row))
    ]
    return [
        candidate if row["id"] == primary["id"] else row
        for row in rows if row["id"] not in replaced_ids or row["id"] == primary["id"]
    ], set()


def _answer_guidance(kind):
    return {
        "pages": "Name the launch pages, such as Home and Contact. A page count alone is insufficient.",
        "content": "State who will provide each item, such as the client providing text and images.",
        "booking_workflow": "State whether staff approve each booking or the system confirms it automatically.",
        "payment_provider": "Name the approved payment provider or explicitly delegate its selection.",
        "deadline": "Provide a full date or a clear duration, such as within two weeks.",
        "budget": "Provide an approved amount with a currency.",
        "design": "Specify the approved design detail, such as a palette or typeface.",
        "hosting": "Name who will provide or manage hosting.",
        "acceptance": "Provide a concrete acceptance check, such as supported browsers.",
    }.get(kind, "State the specific requirement or exclusion the client approved.")


def _can_supersede(analysis, decision_id):
    return any(q["decision_id"] == decision_id and q["can_supersede"]
               for q in analysis["clarifications"]["all_questions"])


def _apply(analysis, entry, today=_today):
    target = _target(analysis, entry["decision_id"])
    rows = analysis["requirements"]
    if entry.get("supersedes") and not _can_supersede(analysis, entry["decision_id"]):
        raise ClarificationError("Only an open conflict or choice can be superseded.")
    history = analysis["clarification_history"]
    historical = analysis["historical_requirements"]
    sources = dict(analysis["sources"])
    index = len(history) + 1
    item = {
        "id": f"clarification-{index:03d}", "entry": entry, "target": target,
        "outcome": "Deferred", "reason": "To be confirmed. The analysis was left unchanged.",
        "evidence": None, "requirement_ids": target["requirement_ids"],
    }
    if entry["action"] == "answer":
        source_id = f"client-answer-{index:03d}"
        answer = entry["answer"]
        sources[source_id] = answer
        source = {"source_id": source_id, "quotation": answer, "start": 0, "end": len(answer)}
        entry_date = date.fromisoformat(entry["recorded_on"]) if "recorded_on" in entry else (today or _today)()
        match, rejection_reason = _matched_answer(
            answer, target, _related_rows(rows, target), today=lambda: entry_date
        )
        proof = verify_requirement({**source, "status": "Confirmed" if match else "Unclear"}, sources)
        item.update(
            evidence={**source, "evidence_verification": proof["evidence_verification"]},
            outcome="Unclear",
            reason=rejection_reason or _answer_guidance(target["requirement_kind"]),
            attribution="Recorded by the user as provided or approved by the client.",
        )
        if match:
            key = target["decision_id"]
            kind = target["requirement_kind"]
            detail = ""
            if kind == "features":
                detail = match.get("decision_id", "")
            elif kind == "content":
                detail = ",".join(sorted(content_assets(match["description"])))
            elif kind in {"pages", "deliverables"}:
                detail = _normalise(match["description"])
            identity = f"{key}|{detail}"
            stable_id = sha256(identity.encode("utf-8", errors="surrogatepass")).hexdigest()[:16]
            candidate = {
                **proof, **match,
                "id": f"req-clarification-{stable_id}",
                "decision_id": match.get("decision_id", key),
                "clarification_decision_id": key,
                "requirement_kind": kind,
                "category": target["category"],
                "reason": item["attribution"],
                "client_confirmation": {"confirmed": True, "source_id": source_id, "answer": answer},
            }
            related = _related_rows(rows, target)
            alternatives = [row for row in related if row.get("alternative_choice")]
            if entry.get("supersedes"):
                if candidate["polarity"] != "inclusion" or any(
                    row["polarity"] == "exclusion" and _contradicts(row, candidate, kind)
                    for row in related
                ):
                    raise ClarificationError("Choose an included value that respects explicit exclusions.")
                if proof["evidence_verification"]["status"] != "Verified":
                    raise ClarificationError("The final answer must have verified evidence.")
                previous = [row for row in related if row["polarity"] != "exclusion"]
                retired = {row["id"] for row in previous}
                historical = [*historical, *[
                    {**row, "superseded_by": item["id"], "superseded_on": entry.get("recorded_on")}
                    for row in previous if row["status"] != "Missing"
                ]]
                candidate["id"] = f"req-supersession-{index:03d}"
                rows = [row for row in rows if row["id"] not in retired] + [candidate]
                item["superseded_requirement_ids"] = sorted(retired)
                conflicts = set()
            elif alternatives:
                conflicts = {row["id"] for row in alternatives}
            else:
                rows, conflicts = _update_rows(rows, target, candidate)
            if not conflicts and kind == "objective" and candidate.get("project_type") in _LIBRARY["missing"]:
                existing = {_kind(row) for row in rows if row.get("status") != "Missing"} | {
                    row.get("decision_id") for row in rows if row.get("decision_id")
                }
                next_number = sum(row["id"].startswith("req-") and row["id"][4:].isdigit() for row in rows) + 1
                for decision, description in _LIBRARY["missing"][candidate["project_type"]].items():
                    if decision not in existing:
                        rows.append(verify_requirement({
                            "id": f"req-{next_number:03d}",
                            "category": _LIBRARY["categories"][decision],
                            "decision_id": decision,
                            "description": description,
                            "status": "Missing",
                            "polarity": None,
                            "reason": "No matching inclusion was found for this decision.",
                            "source_id": analysis["source_id"],
                            "quotation": None,
                            "start": None,
                            "end": None,
                        }, sources))
                        next_number += 1
            item.update(
                outcome="Conflict" if conflicts else "Confirmed",
                reason="The answer conflicts with existing evidence. Review both sources before changing the decision."
                if conflicts else ("The final answer superseded earlier values." if entry.get("supersedes")
                                   else "The client-attributed answer updated the decision."),
                requirement_ids=sorted(conflicts) if conflicts else [candidate["id"]],
            )
            item["target"] = {**target, "requirement_ids": item["requirement_ids"]}
    updated = refresh_analysis({
        **analysis, "requirements": rows, "sources": sources, "clarification_history": [*history, item],
        "historical_requirements": historical,
    }, item)
    if item["outcome"] == "Conflict" and _can_supersede(updated, entry["decision_id"]):
        item["reason"] = "Confirm that the final answer supersedes the earlier values to close this conflict."
    return updated


def restore_analysis(text: str, history: list, today=_today) -> dict:
    """Rebuild a workspace from the original request and recorded entries."""
    if not isinstance(history, list) or len(history) > MAX_CLARIFICATIONS:
        raise ClarificationError(f"Provide a history with at most {MAX_CLARIFICATIONS} entries.")
    clock = today or _today
    entries = [_entry(value, today=clock) for value in history]
    first_date = entries[0].get("recorded_on") if entries else None
    reference_date = date.fromisoformat(first_date) if first_date else clock()
    analysis = analyse_request(text, today=lambda: reference_date)
    for entry in entries:
        analysis = _apply(analysis, entry, today=clock)
    return analysis


def replay_clarifications(text: str, history: list, update: dict, today=_today) -> dict:
    """Reconstruct analysis from the original request and validated update entries."""
    if not isinstance(history, list) or len(history) >= MAX_CLARIFICATIONS:
        raise ClarificationError(f"Provide a history with fewer than {MAX_CLARIFICATIONS} entries.")
    clock = today or _today
    validated_update = _entry(update, today=clock)
    stamped_update = {**validated_update, "recorded_on": clock().isoformat()}
    return restore_analysis(text, [*history, stamped_update], today=clock)
