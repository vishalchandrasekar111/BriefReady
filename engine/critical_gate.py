"""Evaluate predefined critical decisions independently of clarity scoring."""

import json
import re
from pathlib import Path


_LIBRARY = json.loads(
    (Path(__file__).resolve().parents[1] / "rules" / "requirements.json")
    .read_text(encoding="utf-8")
)
_CONFIG = _LIBRARY["critical_gate"]
_UNCLEAR_WORDING = re.compile(
    "|".join(_LIBRARY["context"][key] for key in ("uncertainty", "vagueness")),
    re.IGNORECASE,
)
_OWNER_ALIASES = {
    "we": "client", "i": "client", "us": "client", "me": "client", "our team": "client",
    "you": "developer", "agency": "developer",
}
_CONTENT_ALIASES = {"text": "copy", "images": "photos"}


def _wording(row):
    confirmation = row.get("client_confirmation") or {}
    return confirmation.get("answer") or row.get("decision_value") or row.get("description", "")


def _valid_source(row):
    evidence = (row.get("evidence_verification") or {}).get("status")
    if evidence == "Invalid":
        return False
    if evidence == "Verified":
        return True
    confirmation = row.get("client_confirmation") or {}
    return confirmation.get("confirmed") is True and all(
        isinstance(confirmation.get(key), str) and confirmation[key].strip()
        for key in ("source_id", "answer")
    )


def _matches_decision(row, key, kind):
    return row.get("requirement_kind") == kind or row.get("decision_id") in (key, kind)


def _normalise(text):
    return " ".join(text.casefold().split())


def _conflicting_owners(rows, rule):
    owners = {}
    for row in rows:
        text = _normalise(_wording(row))
        owner = re.search(rule["owner_pattern"], text)
        assets = [match["subject"] for match in re.finditer(rule["subject_pattern"], text)]
        if owner:
            party = owner["owner"]
            for asset in assets or ["content"]:
                key = _CONTENT_ALIASES.get(asset, asset)
                owners.setdefault(key, set()).add((_OWNER_ALIASES.get(party, party), row.get("polarity")))
    return any(
        len({party for party, polarity in entries if polarity == "inclusion"}) > 1
        or any((party, "exclusion") in entries for party, polarity in entries if polarity == "inclusion")
        for entries in owners.values()
    )


def _conflicting(rows, rule):
    polarities = {}
    included_values = set()
    excluded_values = set()
    for row in rows:
        if rule.get("kind") == "deadline" and not row.get("decision_value") and row["status"] == "Unclear":
            continue
        wording = _normalise(row.get("decision_value") or _wording(row))
        key = row.get("decision_id") or wording
        polarity = row.get("polarity")
        polarities.setdefault(key, set()).add(polarity)
        value_pattern = rule.get("value_pattern")
        value = re.search(value_pattern, wording) if value_pattern else None
        comparable = value.group() if value else wording
        if polarity == "inclusion":
            included_values.add(comparable)
        elif polarity == "exclusion":
            excluded_values.add(comparable)
        if row.get("conflicting") is True:
            return True
    if any({"inclusion", "exclusion"} <= values for values in polarities.values()):
        return True
    if rule.get("compare_values") and (
        len(included_values) > 1 or bool(included_values & excluded_values)
    ):
        return True
    if rule.get("owner_pattern") and _conflicting_owners(rows, rule):
        return True
    patterns = rule.get("conflict_patterns", [])
    return bool(patterns) and all(
        any(re.search(pattern, _wording(row), re.IGNORECASE) for row in rows)
        for pattern in patterns
    )


def _evaluate_rows(rows, rule, triggers):
    observed = [row for row in rows if row["status"] != "Missing"]
    context = observed + triggers
    if any(not _valid_source(row) for row in context):
        return "Supporting evidence or client confirmation is missing or invalid."
    if _conflicting(observed, rule) or _conflicting(triggers, {}):
        if rule.get("kind") == "budget":
            return "The project budget figures conflict."
        return "The available requirements contain an unresolved contradiction."
    if any(row["status"] != "Confirmed" for row in context):
        reasons = dict.fromkeys(row["reason"] for row in context
                                if row.get("deadline_kind") and row["status"] == "Unclear")
        return " ".join(["The client has not confirmed a clear decision.", *reasons])

    inclusions = [row for row in observed if row.get("polarity") == "inclusion"]
    excluded_feature = triggers and all(row.get("polarity") == "exclusion" for row in triggers)
    if excluded_feature:
        if inclusions:
            return "Included feature details conflict with the confirmed feature exclusion."
        return None

    if not inclusions:
        if observed:
            return "An exclusion alone does not establish the required decision."
        if rows:
            return "The critical decision is missing."
        return "No matching critical decision was identified."

    pattern = rule.get("specificity_pattern") or rule.get("owner_pattern")
    if not all(
        _wording(row).strip()
        and (not pattern or row.get("page_count_matched") or re.search(pattern, _normalise(_wording(row)))
             or rule.get("kind") == "deadline" and row.get("deadline_kind") and row.get("decision_value"))
        and (not row.get("client_confirmation") or (
            _normalise(_wording(row)) not in {"yes", "no", "ok", "okay"}
            and not _UNCLEAR_WORDING.search(_wording(row))
        ))
        for row in inclusions
    ):
        return "The available requirement is too general to resolve this critical decision."
    return None


def evaluate_critical_gate(requirements: list[dict]) -> dict:
    """Evaluate verified records or explicitly attributed client confirmations.

    Recorded answers use client_confirmation with confirmed, source_id and
    answer fields. Confirmation provenance must come from the caller.
    """
    profiles = _CONFIG["profiles"]
    objectives = [
        row for row in requirements
        if row.get("project_type") in profiles and row.get("polarity") == "inclusion"
    ]
    types = {row["project_type"] for row in objectives}
    profile = next(iter(types)) if len(types) == 1 else None
    if profile is None or not any(
        row["status"] == "Confirmed" and _valid_source(row) for row in objectives
    ):
        return {
            "status": "Not passed",
            "status_label": "Cannot evaluate — project type unknown",
            "project_type": None,
            "total_applicable": 0,
            "resolved_count": 0,
            "unresolved_count": 0,
            "decisions": [],
            "requires_manual_review": True,
            "recommendation": "Confirm whether this is a website or software project before applying a critical requirement profile.",
        }

    decisions = []
    advisory = []
    for key, rule in _CONFIG["decisions"].items():
        rows = [row for row in requirements if _matches_decision(row, key, rule["kind"])]
        trigger = rule.get("trigger_rule")
        triggers = [row for row in requirements if trigger and row.get("rule_id") == trigger]
        alternate = rule.get("alternate_detail_pattern")
        if alternate:
            rows.extend(
                row for row in triggers
                if row.get("polarity") == "inclusion" and re.search(alternate, _normalise(_wording(row)))
            )
        if key == "main_functionality" and any(
            row["status"] == "Confirmed" and row.get("polarity") == "inclusion" and _valid_source(row)
            for row in rows
        ):
            rows = [row for row in rows if not row.get("tentative_feature") or row.get("conflicting")]
        if trigger and triggers and all(row.get("tentative_feature") for row in triggers):
            continue
        observed_profile = rule.get("when_observed")
        observed = any(row["status"] != "Missing" for row in rows)
        if key == "payment_provider" and not triggers and not any(
            row.get("polarity") == "inclusion" or row.get("conflicting") for row in rows
        ):
            continue
        applies = key in profiles[profile] or (
            observed_profile in (profile, "both") and observed
        ) or (not observed_profile and trigger and bool(triggers or rows)) or (
            trigger and bool(triggers) and all(row.get("polarity") == "exclusion" for row in triggers)
        ) or (rule.get("when_conflicting") and _conflicting(
            [row for row in rows if row["status"] != "Missing"], rule
        ))
        if not applies and not (trigger and triggers and any(
            row.get("polarity") == "inclusion" for row in triggers
        )):
            continue
        reason = _evaluate_rows(rows, rule, triggers)
        decision = {
            "decision_id": key,
            "label": rule["label"],
            "status": "Unresolved" if reason else "Resolved",
            "supporting_requirement_ids": sorted({row["id"] for row in rows + triggers if row.get("id")}),
            "reason": reason,
        }
        if applies:
            decisions.append(decision)
        elif reason:
            decision["reason"] = "Confirm a payment provider or delegate the choice to the developer."
            advisory.append(decision)

    unresolved = sum(item["status"] == "Unresolved" for item in decisions)
    status = "Not passed" if unresolved else "Passed"
    return {
        "status": status,
        "status_label": status,
        "project_type": profile,
        "total_applicable": len(decisions),
        "resolved_count": len(decisions) - unresolved,
        "unresolved_count": unresolved,
        "decisions": decisions,
        "advisory_decisions": advisory,
        "requires_manual_review": False,
        "recommendation": (
            "Clarify the unresolved critical decisions." if unresolved
            else "The predefined critical decisions are resolved. Review the full project brief."
        ),
    }
