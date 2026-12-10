"""Calculate a weighted clarity score from verified requirement decisions."""

import json
from fractions import Fraction
from pathlib import Path


_WEIGHTS = json.loads(
    (Path(__file__).resolve().parents[1] / "rules" / "requirements.json")
    .read_text(encoding="utf-8")
)["clarity_weights"]
_STATUS_VALUES = {"Confirmed": Fraction(1), "Unclear": Fraction(1, 2), "Missing": Fraction(0)}
_THRESHOLD = 60

if sum(_WEIGHTS.values()) != 100 or any(
    type(weight) is not int or weight <= 0 for weight in _WEIGHTS.values()
):
    raise ValueError("Clarity weights must be positive integers that total 100.")


def _normalise(text: str) -> str:
    return " ".join(text.casefold().split())


def _decision_key(requirement: dict) -> tuple[str, str]:
    decision_id = requirement.get("decision_id")
    if decision_id:
        return "id", decision_id
    return "description", _normalise(requirement["description"])


def _score_decision(requirements: list[dict]) -> tuple[str, Fraction, bool]:
    usable = [
        row for row in requirements
        if row.get("eligible_for_clarity") is not False
        and row.get("evidence_verification", {}).get("status") != "Invalid"
    ]
    if not usable:
        status = "Missing" if all(row["status"] == "Missing" for row in requirements) else "Unclear"
        return status, Fraction(0), False

    polarities = {
        row.get("polarity") for row in usable if row["status"] != "Missing"
    }
    confirmed_values = {
        _normalise(row["decision_value"])
        for row in usable
        if row["status"] == "Confirmed" and row.get("decision_value")
    }
    conflicting = {"inclusion", "exclusion"} <= polarities or len(confirmed_values) > 1
    status = max((row["status"] for row in usable), key=_STATUS_VALUES.__getitem__)
    if conflicting:
        status = "Unclear"
    return status, _STATUS_VALUES[status], conflicting


def _display(value: Fraction) -> float:
    return float(round(value, 2))


def calculate_clarity_score(requirements: list[dict]) -> dict:
    """Score verified requirements, counting each relevant decision once per category.

    Status counts describe unique decisions. An invalid-only decision remains
    in the average at zero. A verified mention can support that same decision.
    """
    grouped = {category: {} for category in _WEIGHTS}
    for row in requirements:
        grouped[row["category"]].setdefault(_decision_key(row), []).append(row)

    categories = {}
    overall = Fraction(0)
    counts = dict.fromkeys(_STATUS_VALUES, 0)
    for category, weight in _WEIGHTS.items():
        decisions = []
        total = Fraction(0)
        category_counts = dict.fromkeys(_STATUS_VALUES, 0)
        for (key_type, key), rows in sorted(grouped[category].items()):
            status, value, conflicting = _score_decision(rows)
            total += value
            category_counts[status] += 1
            counts[status] += 1
            decisions.append({
                "decision_id": key if key_type == "id" else None,
                "descriptions": sorted({row["description"] for row in rows}),
                "status": status,
                "value": _display(value),
                "conflicting": conflicting,
            })

        clarity = total / len(decisions) if decisions else Fraction(0)
        contribution = weight * clarity
        overall += contribution
        categories[category] = {
            "weight": weight,
            "clarity": _display(clarity),
            "contribution": _display(contribution),
            "status_counts": category_counts,
            "decisions": decisions,
        }

    return {
        "overall_percentage": _display(overall),
        "categories": categories,
        "category_weights": dict(_WEIGHTS),
        "status_counts": counts,
        "threshold_percentage": _THRESHOLD,
        "recommendation": (
            "Major clarification required." if overall < _THRESHOLD
            else "Continue resolving remaining gaps."
        ),
    }
