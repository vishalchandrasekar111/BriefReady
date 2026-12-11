"""Replay explicitly attributed answers against server-derived decisions."""

import re
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256

from .clarification import _GATE_RULES, _confirmed, _kind, _normalise
from .critical_gate import _CONTENT_ALIASES, _conflicting_owners, _matches_decision
from .evidence import verify_requirement
from .extractor import _LIBRARY, _local_cues, analyse_request, extract_request, refresh_analysis


MAX_ANSWER_LENGTH = 600
MAX_CLARIFICATIONS = 20
_IST = timezone(timedelta(hours=5, minutes=30))


def _today() -> date:
    return datetime.now(_IST).date()
_PAGE_COUNT = re.compile(r"(?:\d+|one|two|three|four|five)\s+pages?", re.IGNORECASE)
_PAGE_NAME = re.compile(
    r"^(?:home|about(?:\s+us)?|menu|contact(?:\s+us)?|gallery|services?|pricing|blog|"
    r"products?|faq|book(?:ing)?|testimonials?|reviews?|(?:our\s+)?team|"
    r"(?:our\s+)?story|reservations?|locations?|careers|events|news|portfolio|"
    r"shop|offers|specials|checkout|cart)(?:\s*pages?)?$",
    re.IGNORECASE,
)
_PAGE_LIST_SEP = re.compile(r"\s*(?:,\s*(?:and\s+)?|/\s*|\band\b\s*)\s*", re.IGNORECASE)
_BARE_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b")
_MONTH_FIRST_DATE = re.compile(
    r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",
    re.IGNORECASE,
)
_DAY_FIRST_DATE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+"
    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"(?:\s+(\d{4}))?\b",
    re.IGNORECASE,
)
_MONTH_NUMBERS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_BARE_DURATION = re.compile(r"(?:[1-9]\d*|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:business\s+)?(?:days?|weeks?|months?)\.?", re.I)
_CONTENT_OPTION = re.compile(
    r"(?:the client supplies and approves the content|"
    r"the developer drafts the content for client approval)\.?",
    re.IGNORECASE,
)
_HOSTING_OPTION = re.compile(r"the client provides an existing hosting account\.?", re.IGNORECASE)
_BOOKING_MODES = {
    "staff approval": re.compile(r"\b(?:staff|admins?)\s+(?:review and )?(?:approve|confirm)\b|\bmanually approved\b", re.I),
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
                "decision_id", "label", "category", "requirement_kind", "requirement_ids"
            )}
    # A later answer can contradict an answer recorded earlier in this session.
    for item in reversed(analysis["clarification_history"]):
        if item["entry"]["decision_id"] == decision_id and item["outcome"] in {"Confirmed", "Conflict"}:
            return item["target"]
    raise ClarificationError("This decision is not open for clarification in the current analysis.")


def _validate_deadline_dates(text: str, current_date: date):
    for match in _BARE_ISO_DATE.finditer(text):
        raw = match.group(0)
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            return f"The date {raw} is not a valid calendar date."
        if parsed < current_date:
            return f"The date {raw} is in the past. Provide a current or future delivery date."

    for match in _NUMERIC_DATE.finditer(text):
        raw = match.group(0)
        first, second, year_text = int(match.group(1)), int(match.group(2)), match.group(3)
        year = 2000 + int(year_text) if len(year_text) == 2 else int(year_text)
        if 1 <= first <= 12 and 1 <= second <= 12 and first != second:
            return (
                f"The date {raw} is ambiguous between DD/MM and MM/DD. "
                "Ask the client to confirm the date format."
            )
        if first > 12 and 1 <= second <= 12:
            day, month = first, second
        elif 1 <= first <= 12 and second > 12:
            month, day = first, second
        elif first == second and 1 <= first <= 12:
            month = day = first
        else:
            return f"The date {raw} is not a valid calendar date."
        try:
            parsed = date(year, month, day)
        except ValueError:
            return f"The date {raw} is not a valid calendar date."
        if parsed < current_date:
            return f"The date {raw} is in the past. Provide a current or future delivery date."

    for pattern, month_group, day_group, year_group in (
        (_MONTH_FIRST_DATE, 1, 2, 3),
        (_DAY_FIRST_DATE, 2, 1, 3),
    ):
        for match in pattern.finditer(text):
            month = _MONTH_NUMBERS[match.group(month_group)[:3].casefold()]
            day = int(match.group(day_group))
            year_text = match.group(year_group)
            if not year_text:
                if (month, day) == (2, 29):
                    return "No year given; please include the year."
                try:
                    parsed = date(current_date.year, month, day)
                except ValueError:
                    return f"The date {match.group(0)} is not a valid calendar date."
                if parsed < current_date:
                    return "No year given; please include the year."
                continue
            try:
                parsed = date(int(year_text), month, day)
            except ValueError:
                return f"The date {match.group(0)} is not a valid calendar date."
            if parsed < current_date:
                return f"The date {match.group(0)} is in the past. Provide a current or future delivery date."
    return None


def _matched_answer(answer, target, related, today=_today):
    """Match one bounded answer against the selected decision's vocabulary."""
    kind = target["requirement_kind"]
    cues = _local_cues(answer)
    if not kind or "uncertainty" in cues or "vagueness" in cues or "?" in answer:
        return None, None
    text = answer.strip()
    probe = text
    if kind == "deadline":
        date_error = _validate_deadline_dates(text, (today or _today)())
        if date_error:
            return None, date_error
        probe = f"Within {text}" if _BARE_DURATION.fullmatch(text) else f"Deadline: {text}"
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
        cleaned = text.rstrip(".").strip()
        parts = [part.strip() for part in _PAGE_LIST_SEP.split(cleaned) if part.strip()]
        if len(parts) >= 2:
            if re.search(r"\s+pages$", parts[-1], re.IGNORECASE):
                stripped_last = re.sub(r"\s+pages$", "", parts[-1], flags=re.IGNORECASE).strip()
                if _PAGE_NAME.fullmatch(stripped_last):
                    parts[-1] = stripped_last
            if all(_PAGE_NAME.fullmatch(part) for part in parts):
                normalised_parts = [
                    re.sub(r"\s*pages?$", "", _normalise(part).replace("homepage", "home"))
                    for part in parts
                ]
                if len(set(normalised_parts)) != len(parts):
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
    if kind == "pages" and any(_PAGE_COUNT.fullmatch(row["description"]) for row in matches):
        return None, None
    if len({row["polarity"] for row in matches}) != 1:
        return None, None
    descriptions = list(dict.fromkeys(row["description"] for row in matches))
    if len(descriptions) > 1 and kind not in {"pages", "deliverables"}:
        return None, None
    first = matches[0]
    return {
        **{key: first[key] for key in ("rule_id", "project_type", "decision_id", "decision_value", "polarity") if key in first},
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


def _content_asset(row):
    pattern = _GATE_RULES["content_responsibility"]["subject_pattern"]
    match = re.search(pattern, _normalise(row["description"]))
    asset = match["subject"] if match else "content"
    return _CONTENT_ALIASES.get(asset, asset)


def _same_component(row, candidate, kind):
    if kind == "content":
        return _content_asset(row) == _content_asset(candidate)
    if kind in {"pages", "deliverables"}:
        def _norm_item(part):
            norm = _normalise(part).replace("homepage", "home")
            return re.sub(r"\s+pages?$", "", norm) if kind == "pages" else norm

        selected = {_norm_item(part) for part in candidate["description"].split(", ")}
        existing = {_norm_item(part) for part in row["description"].split(", ")}
        return existing <= selected
    return _same_feature(row, candidate, kind)


def _contradicts(row, candidate, kind):
    if not _same_feature(row, candidate, kind):
        return False
    if row.get("conflicting") or "both an inclusion and an exclusion" in row.get("reason", ""):
        return True
    if not _confirmed(row):
        return False
    if kind == "content":
        return _conflicting_owners([row, candidate], _GATE_RULES["content_responsibility"])
    old = _normalise(row.get("decision_value") or row["description"])
    new = _normalise(candidate.get("decision_value") or candidate["description"])
    if kind == "objective" and row["polarity"] == candidate["polarity"]:
        return row.get("project_type") != candidate.get("project_type")
    if row["polarity"] != candidate["polarity"]:
        return old == new or kind in {"features", "deadline", "budget", "booking_workflow", "payment_provider"}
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
            or row.get("clarification_decision_id") == target["decision_id"]
            or kind == "objective" and row.get("project_type") == candidate.get("project_type")
            or _normalise(row["description"]) == _normalise(candidate["description"])
            and row["polarity"] == candidate["polarity"]
        )
    ]
    if not replacements:
        return [*rows, candidate], set()
    # Other named features and pages are independent, even when one gate lists them together.
    if kind in {"features", "pages", "content", "deliverables"}:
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


def _apply(analysis, entry, today=_today):
    target = _target(analysis, entry["decision_id"])
    rows = analysis["requirements"]
    history = analysis["clarification_history"]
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
            reason=rejection_reason or "Relevance or specificity could not be verified by the rules. Review the answer manually.",
            attribution="Recorded by the user as provided or approved by the client.",
        )
        if match:
            key = target["decision_id"]
            kind = target["requirement_kind"]
            detail = ""
            if kind == "features":
                detail = match.get("decision_id", "")
            elif kind == "content":
                detail = _content_asset(match)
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
                reason="The answer conflicts with existing evidence. Both sources were retained for review."
                if conflicts else "The client-attributed answer updated the decision.",
                requirement_ids=sorted(conflicts) if conflicts else [candidate["id"]],
            )
            item["target"] = {**target, "requirement_ids": item["requirement_ids"]}
    return refresh_analysis({
        **analysis, "requirements": rows, "sources": sources, "clarification_history": [*history, item],
    }, item)


def restore_analysis(text: str, history: list, today=_today) -> dict:
    """Rebuild a workspace from the original request and recorded entries."""
    if not isinstance(history, list) or len(history) > MAX_CLARIFICATIONS:
        raise ClarificationError(f"Provide a history with at most {MAX_CLARIFICATIONS} entries.")
    clock = today or _today
    entries = [_entry(value, today=clock) for value in history]
    analysis = analyse_request(text)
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
