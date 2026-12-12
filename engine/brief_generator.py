"""Build the project brief and checklist from verified analysis records."""

import re
from hashlib import sha256

from .clarification import _GATE_RULES, _confirmed, _normalise, generate_clarifications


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
        "delegated": row.get("delegated", False),
        "evidence": _evidence_reference(row),
    }


def _checklist(inclusions):
    items = {}
    for row in inclusions:
        kind = row.get("requirement_kind")
        text = _normalise(row["description"])
        product_objective = kind == "objective" and row.get("project_type") in {"website", "software"}
        if row.get("delegated"):
            continue
        if kind not in {"pages", "deliverables", "features"} and not product_objective:
            continue
        if _COUNT_ONLY.fullmatch(text) or "responsive" in text or "mobile-friendly" in text:
            # A page count or responsive constraint belongs in the brief.
            continue
        key = row.get("decision_id") if kind != "pages" or row.get("decision_id") != "pages" else None
        key = key or f"{kind}:{text}"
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
        if not (section["confirmed_requirements"] or section["stated_details"]
                or any(not r["optional"] for r in section["to_be_confirmed"])):
            continue
        lines.extend(["", category])
        for item in section["confirmed_requirements"]:
            marker = " — delegated choice" if item["delegated"] else ""
            lines.append(f"- {item['description']}{marker}")
        for item in section["stated_details"]:
            tail = f" ({item['detail']}: To be confirmed)" if item["detail"] else ""
            lines.append(f"- {item['label']}: {item['description']}{tail}")
        lines.extend(f"- Confirm {item['description']}" for item in section["to_be_confirmed"]
                     if not item["optional"] and not item["shown_as_stated"])
    optional = [item["description"] for section in brief["categories"].values()
                for item in section["to_be_confirmed"] if item["optional"] and not item["shown_as_stated"]]
    if optional:
        lines.extend(["", "Optional details", *(f"- {description}" for description in optional)])
    if brief["confirmed_exclusions"]:
        lines.extend(["", "Confirmed exclusions"])
        lines.extend(f"- {item['description']}" for item in brief["confirmed_exclusions"])
    lines.extend(["", "Original client request", brief["original_request"]])
    return "\n".join(lines)


def _updated_request(confirmed, unresolved, stated):
    """Summarise current client-attributed decisions without replaying raw answers."""
    sections = (
        ("Project scope", {"objective", "pages", "deliverables", "features", "booking_workflow", "design", "technology"}),
        ("Delivery and ownership", {"deadline", "budget", "content", "hosting", "payment_provider", "acceptance"}),
    )
    lines = ["Here is the project request as currently agreed."]
    unique_records = {}
    for row in confirmed:
        key = row.get("decision_id")
        if not key or key == "pages" and row.get("requirement_kind") == "pages":
            key = _normalise(row["description"])
        unique_records.setdefault((key, row["polarity"], row.get("delegated", False)), row)
    records = list(unique_records.values())
    included = [r for r in records if r["polarity"] == "inclusion" and not r.get("delegated")]
    labels = {"budget": "Project budget", "deadline": "Delivery", "payment_provider": "Payment provider"}

    def description(row):
        label = labels.get(row.get("requirement_kind"))
        return f"{label}: {row['description']}" if label else row["description"]

    def add_section(title, values):
        unique = {}
        for value in values:
            unique.setdefault(_normalise(value.rstrip(".")), value.rstrip("."))
        if unique:
            lines.extend(("", title, *(f"- {value}" for value in unique.values())))

    for label, kinds in sections:
        add_section(label, (description(r) for r in included if r.get("requirement_kind") in kinds))
    add_section("Exclusions", (r["description"] for r in records if r["polarity"] == "exclusion"))
    add_section("Decisions delegated to the developer",
                (r["description"] for r in records if r.get("delegated")))
    def pending_label(item):
        key = item["decision_id"]
        if key.startswith("design:"):
            return f"Design preferences ({item['description']})"
        return _GATE_RULES.get(key, {}).get("label", item["description"])

    add_section("Stated preferences and timing", (
        f"{item['label']}: {item['description']}" for item in stated
    ))
    timing_details = {
        item["decision_id"]: "Delivery year" if item["detail"] == "Year" else item["detail"]
        for item in stated if item["label"] == "Delivery timing"
    }
    add_section("Pending decisions", (
        timing_details.get(issue["decision_id"]) or pending_label(issue)
        for issue in unresolved if not issue["optional"]
    ))
    add_section("Clarified with the client", (
        r["category"] for r in confirmed if r.get("client_confirmation")
    ))
    return "\n".join(lines)


def generate_project_review(analysis: dict) -> dict:
    """Generate the brief, checklist and questions without changing analysis inputs."""
    questions, unresolved, conflicts = generate_clarifications(analysis)
    rows = analysis["requirements"]
    by_id = {row["id"]: row for row in rows}
    confirmed = [row for row in rows if _confirmed(row) and row["id"] not in conflicts
                 and not row.get("page_count_matched")]
    inclusions = [row for row in confirmed if row.get("polarity") == "inclusion"]
    categories = {
        category: {"confirmed_requirements": [], "stated_details": [], "to_be_confirmed": []}
        for category in analysis["clarity_score"]["category_weights"]
    }
    for row in inclusions:
        categories[row["category"]]["confirmed_requirements"].append(_brief_entry(row))
    stated = []
    for item in unresolved:
        evidence_rows = [by_id[identifier] for identifier in item["requirement_ids"] if identifier in by_id]
        group = categories[item["category"]]
        additions = []
        for row in evidence_rows:
            if (row["status"] != "Unclear" or row.get("polarity") != "inclusion"
                    or row["id"] in conflicts or row.get("evidence_verification", {}).get("status") != "Verified"):
                continue
            if row.get("stated_preference"):
                label, detail = "Design preference", None
            elif row.get("deadline_kind") and row.get("unresolved_detail"):
                label, detail = "Delivery timing", row["unresolved_detail"]
            else:
                continue
            additions.append({
                "label": label, "detail": detail, "description": row["description"],
                "decision_id": item["decision_id"], "requirement_ids": [row["id"]],
                "evidence": _evidence_reference(row),
            })
        group["stated_details"].extend(additions)
        stated.extend(additions)
        group["to_be_confirmed"].append({
            **item, "shown_as_stated": bool(additions),
            "evidence": [_evidence_reference(row) for row in evidence_rows],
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
        "updated_request_text": _updated_request(confirmed, unresolved, stated),
        "deliverables_checklist": _checklist(inclusions),
        "clarifications": questions,
    }
