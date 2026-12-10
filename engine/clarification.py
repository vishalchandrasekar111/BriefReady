"""Build prioritised clarification questions from the existing analysis."""

import json
from hashlib import sha256
from pathlib import Path


_RULES_PATH = Path(__file__).resolve().parents[1] / "rules"
_TEMPLATES = json.loads((_RULES_PATH / "clarification_options.json").read_text(encoding="utf-8"))
_REQUIREMENT_RULES = json.loads((_RULES_PATH / "requirements.json").read_text(encoding="utf-8"))
_GATE_RULES = _REQUIREMENT_RULES["critical_gate"]["decisions"]
_CATEGORIES = _REQUIREMENT_RULES["categories"]
_TEMPLATE_BY_KIND = {
    **{rule["kind"]: key for key, rule in _GATE_RULES.items()},
    **{key: key for key in ("design", "hosting", "acceptance", "budget")},
}
_HIGH = {"Scope and deliverables", "Functional requirements", "Budget", "Deadline"}
_PRIORITIES = {"Critical": 0, "High": 1, "Normal": 2}
_SUGGESTION = "Suggestion — not from client."
_IMMEDIATE_LIMIT = 5


def _normalise(text):
    return " ".join(text.casefold().split())


def _kind(row):
    return row.get("requirement_kind") or row.get("decision_id")


def _confirmed(row):
    return (
        row["status"] == "Confirmed"
        and row.get("evidence_verification", {}).get("status") == "Verified"
        and row.get("eligible_for_clarity") is not False
    )


def _issue(decision_id, category, label, priority, reason, template, related_ids=(), *, kind=None):
    return {
        "decision_id": decision_id,
        "category": category,
        "requirement_kind": kind,
        "label": label,
        "priority": priority,
        "reason": reason,
        "template": template,
        "requirement_ids": set(related_ids),
        "affected_items": set(),
    }


def _critical_issues(gate):
    issues = {}
    matched = {}
    for item in gate["decisions"]:
        if item["status"] != "Unresolved":
            continue
        key = item["decision_id"]
        kind = _GATE_RULES[key]["kind"]
        issues[key] = _issue(
            key, _CATEGORIES[kind], item["label"], "Critical", item["reason"],
            key, item["supporting_requirement_ids"], kind=kind,
        )
        matched[kind] = key
    if gate["requires_manual_review"]:
        issues["project_type"] = _issue(
            "project_type", "Project objective", "Project type", "Critical",
            gate["recommendation"], "project_type", kind="objective",
        )
        matched["objective"] = "project_type"
    return issues, matched


def _conflicts(analysis, matched):
    """Identify which individual statements cannot be presented as confirmed."""
    rows = analysis["requirements"]
    conflicts = {row["id"] for row in rows if row.get("conflicting")}
    for category, score in analysis["clarity_score"]["categories"].items():
        for decision in score["decisions"]:
            if not decision["conflicting"]:
                continue
            conflicts.update(
                row["id"] for row in rows if row["category"] == category and (
                    row.get("decision_id") == decision["decision_id"]
                    if decision["decision_id"] else row["description"] in decision["descriptions"]
                )
            )
    for item in analysis["critical_gate"]["decisions"]:
        reason = (item["reason"] or "").casefold()
        if item["status"] != "Unresolved" or not any(word in reason for word in ("contradiction", "conflict")):
            continue
        key = item["decision_id"]
        # The scorer already isolates conflicting features within the broad
        # main-functionality decision. Keep unrelated confirmed features.
        if key == "main_functionality":
            continue
        conflicts.update(
            row["id"] for row in rows
            if row["id"] in item["supporting_requirement_ids"] and matched.get(_kind(row)) == key
        )
    return conflicts


def _reason(row, conflicts):
    if row["id"] in conflicts:
        return "The available requirements conflict."
    evidence = row.get("evidence_verification", {})
    if evidence.get("status") == "Invalid":
        return evidence.get("reason") or "Supporting evidence needs manual review."
    if row["status"] == "Confirmed":
        return "Supporting evidence needs manual review."
    return row["reason"]


def _add_requirement_issues(rows, issues, matched, conflicts):
    for row in rows:
        if _confirmed(row) and row["id"] not in conflicts:
            continue
        kind = _kind(row)
        key = matched.get(kind) or row.get("decision_id") or f"{kind}:{_normalise(row['description'])}"
        if len(key) > 256:
            key = "decision-" + sha256(key.encode("utf-8", errors="surrogatepass")).hexdigest()[:24]
        if key not in issues:
            template = _TEMPLATE_BY_KIND.get(kind, "feature" if kind == "features" else None)
            issues[key] = _issue(
                key, row["category"], row["description"], "High" if row["category"] in _HIGH else "Normal",
                _reason(row, conflicts), template, kind=kind,
            )
        issue = issues[key]
        issue["requirement_ids"].add(row["id"])
        if row["status"] != "Missing" and (
            issue["label"] != row["description"] or issue["template"] == "feature"
        ):
            issue["affected_items"].add(row["description"])


def _as_question(issue):
    template = _TEMPLATES.get(issue["template"], {})
    text = template.get("question") or f"What should be confirmed about “{issue['label']}”?"
    if issue["affected_items"]:
        text += " Items to clarify — " + ", ".join(sorted(issue["affected_items"])) + "."
    return {
        "id": "question-" + sha256(issue["decision_id"].encode("utf-8", errors="surrogatepass")).hexdigest()[:16],
        "decision_id": issue["decision_id"],
        "category": issue["category"],
        "requirement_kind": issue["requirement_kind"],
        "label": issue["label"],
        "requirement_ids": sorted(issue["requirement_ids"]),
        "question": text,
        "priority": issue["priority"],
        "reason": issue["reason"],
        "suggested_options": [{"text": option, "label": _SUGGESTION} for option in template.get("options", [])],
        "allow_custom_answer": True,
        "defer_option": "To be confirmed",
        **({"source_reference": issue["source_reference"]} if "source_reference" in issue else {}),
    }


def generate_clarifications(analysis: dict) -> tuple[dict, list[dict], set[str]]:
    """Return question output, brief entries for unresolved decisions and conflict IDs."""
    issues, matched = _critical_issues(analysis["critical_gate"])
    conflicts = _conflicts(analysis, matched)
    _add_requirement_issues(analysis["requirements"], issues, matched, conflicts)
    unresolved = [
        {
            "decision_id": issue["decision_id"],
            "category": issue["category"],
            "description": issue["label"],
            "status": "To be confirmed",
            "reason": issue["reason"],
            "requirement_ids": sorted(issue["requirement_ids"]),
        }
        for issue in issues.values()
    ]
    for item in analysis["manual_review"]:
        if not item.get("quotation"):
            continue
        key = f"manual_review:{item['source_id']}:{item['start']}:{item['end']}"
        issue = _issue(key, None, item["quotation"], "Normal", item["status"], "manual_review")
        issue["affected_items"].add(item["quotation"])
        issue["source_reference"] = {field: item[field] for field in ("source_id", "quotation", "start", "end")}
        issues[key] = issue

    # Python's stable sort keeps gate order and source order within each priority.
    questions = [_as_question(item) for item in sorted(issues.values(), key=lambda item: _PRIORITIES[item["priority"]])]
    immediate = questions[:_IMMEDIATE_LIMIT]
    lines = []
    for index, question in enumerate(immediate, 1):
        lines.append(f"{index}. [{question['priority']}] {question['question']}")
        lines.extend(f"   - {option['label']} {option['text']}" for option in question["suggested_options"])
    return {
        "all_questions": questions,
        "prioritised_questions": immediate,
        "prioritised_questions_text": "\n".join(lines),
    }, unresolved, conflicts
