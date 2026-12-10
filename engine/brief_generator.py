"""Build the project brief and checklist from verified analysis records."""

import re
from hashlib import sha256

from .clarification import _confirmed, _normalise, generate_clarifications


_COUNT_ONLY = re.compile(r"(?:\d+|one|two|three|four|five)\s+pages?")


def _evidence_reference(row):
    evidence = row.get("evidence_verification", {})
    return {
        "requirement_id": row["id"],
        "status": evidence.get("status"),
        "source_id": row.get("source_id"),
        "quotation": row.get("quotation"),
        "start": row.get("start"),
        "end": row.get("end"),
        "utf16_start": evidence.get("utf16_start"),
        "utf16_end": evidence.get("utf16_end"),
    }


def _brief_entry(row):
    return {
        "requirement_id": row["id"],
        "decision_id": row.get("decision_id"),
        "category": row["category"],
        "description": row["description"],
        "status": "Confirmed",
        "evidence": _evidence_reference(row),
    }


def _checklist(inclusions):
    items = {}
    for row in inclusions:
        kind = row.get("requirement_kind")
        text = _normalise(row["description"])
        product_objective = kind == "objective" and row.get("project_type") in {"website", "software"}
        if kind not in {"pages", "deliverables", "features"} and not product_objective:
            continue
        if _COUNT_ONLY.fullmatch(text) or "responsive" in text:
            # A page count or responsive constraint belongs in the brief.
            continue
        key = row.get("decision_id") or f"{kind}:{text}"
        if key not in items:
            items[key] = {
                "id": "deliverable-" + sha256(key.encode("utf-8", errors="surrogatepass")).hexdigest()[:16],
                "description": row["description"],
                "category": row["category"],
                "requirement_ids": [],
                "checked": False,
            }
        items[key]["requirement_ids"].append(row["id"])
    return list(items.values())


def _plain_text(brief):
    lines = [
        "Project brief",
        f"Clarity: {brief['clarity_percentage']:g}%",
        f"Critical Requirement Gate: {brief['critical_gate_status']}",
    ]
    for category, section in brief["categories"].items():
        lines.extend(["", category])
        lines.extend(f"- {item['description']}" for item in section["confirmed_requirements"])
        lines.extend(f"- {item['description']} — To be confirmed" for item in section["to_be_confirmed"])
        if not any(section.values()):
            lines.append("- To be confirmed")
    if brief["confirmed_exclusions"]:
        lines.extend(["", "Confirmed exclusions"])
        lines.extend(f"- {item['description']}" for item in brief["confirmed_exclusions"])
    lines.extend(["", "Original client request", brief["original_request"]])
    return "\n".join(lines)


def generate_project_review(analysis: dict) -> dict:
    """Generate the brief, checklist and questions without changing analysis inputs."""
    questions, unresolved, conflicts = generate_clarifications(analysis)
    rows = analysis["requirements"]
    by_id = {row["id"]: row for row in rows}
    confirmed = [row for row in rows if _confirmed(row) and row["id"] not in conflicts]
    inclusions = [row for row in confirmed if row.get("polarity") == "inclusion"]
    categories = {
        category: {"confirmed_requirements": [], "to_be_confirmed": []}
        for category in analysis["clarity_score"]["category_weights"]
    }
    for row in inclusions:
        categories[row["category"]]["confirmed_requirements"].append(_brief_entry(row))
    for item in unresolved:
        categories[item["category"]]["to_be_confirmed"].append({
            **item,
            "evidence": [
                _evidence_reference(by_id[requirement_id])
                for requirement_id in item["requirement_ids"] if requirement_id in by_id
            ],
        })
    brief = {
        "original_request": analysis["original_request"],
        "clarity_percentage": analysis["clarity_score"]["overall_percentage"],
        "critical_gate_status": analysis["critical_gate"]["status"],
        "categories": categories,
        "confirmed_exclusions": [_brief_entry(row) for row in confirmed if row.get("polarity") == "exclusion"],
    }
    return {
        "project_brief": brief,
        "project_brief_text": _plain_text(brief),
        "deliverables_checklist": _checklist(inclusions),
        "clarifications": questions,
    }
