import json
from itertools import product
from pathlib import Path

import pytest

from engine.clarity_score import calculate_clarity_score
from engine.evidence import verify_requirement
from engine.extractor import analyse_request


WEIGHTS = {
    "Project objective": 15,
    "Scope and deliverables": 25,
    "Functional requirements": 20,
    "Deadline": 10,
    "Budget": 10,
    "Responsibilities": 10,
    "Acceptance criteria": 10,
}


def decision(category, status, description=None, **fields):
    return {
        "category": category,
        "status": status,
        "description": description or category,
        "polarity": None if status == "Missing" else "inclusion",
        "eligible_for_clarity": True,
        "evidence_verification": {"status": "Not required" if status == "Missing" else "Verified"},
        **fields,
    }


@pytest.mark.parametrize(("status", "expected"), [("Confirmed", 100), ("Missing", 0), ("Unclear", 50)])
def test_uniform_statuses(status, expected):
    result = calculate_clarity_score([decision(category, status) for category in WEIGHTS])
    assert result["overall_percentage"] == expected
    assert result["status_counts"][status] == 7


def test_weights_and_empty_categories():
    config = Path(__file__).resolve().parents[1] / "rules" / "requirements.json"
    assert json.loads(config.read_text(encoding="utf-8"))["clarity_weights"] == WEIGHTS
    result = calculate_clarity_score([])
    assert sum(result["category_weights"].values()) == 100
    assert result["overall_percentage"] == 0
    for category, weight in WEIGHTS.items():
        assert result["categories"][category] == {
            "weight": weight,
            "clarity": 0,
            "contribution": 0,
            "status_counts": {"Confirmed": 0, "Unclear": 0, "Missing": 0},
            "decisions": [],
        }


def test_illustrative_proposal_example():
    result = calculate_clarity_score([
        decision("Project objective", "Confirmed"),
        decision("Scope and deliverables", "Unclear"),
        decision("Functional requirements", "Unclear"),
        decision("Deadline", "Unclear"),
        decision("Budget", "Confirmed"),
        decision("Responsibilities", "Missing"),
        decision("Acceptance criteria", "Missing"),
    ])
    assert [item["contribution"] for item in result["categories"].values()] == [
        15, 12.5, 10, 5, 10, 0, 0
    ]
    assert result["overall_percentage"] == 52.5


def test_category_averages_unique_decisions_without_counting_duplicate_mentions():
    category = "Functional requirements"
    requirements = [
        decision(category, "Confirmed", "User login"),
        decision(category, "Unclear", "CSV exports"),
        decision(category, "Missing", "Admin dashboard"),
        decision(category, "Confirmed", " USER   LOGIN "),
    ]
    result = calculate_clarity_score(requirements)
    breakdown = result["categories"][category]
    assert breakdown["clarity"] == 0.5
    assert breakdown["contribution"] == 10
    assert breakdown["status_counts"] == {"Confirmed": 1, "Unclear": 1, "Missing": 1}
    assert calculate_clarity_score(list(reversed(requirements))) == result


def test_conflicting_polarities_share_one_decision_with_half_credit():
    category = "Functional requirements"
    result = calculate_clarity_score([
        decision(category, "Confirmed", "Online payments"),
        decision(category, "Confirmed", "Online payments", polarity="exclusion"),
    ])
    [item] = result["categories"][category]["decisions"]
    assert item["status"] == "Unclear"
    assert item["value"] == 0.5
    assert item["conflicting"]


def test_different_confirmed_budgets_share_one_decision():
    result = analyse_request("Budget is USD 400. Budget is USD 500.")
    [budget] = result["clarity_score"]["categories"]["Budget"]["decisions"]
    assert budget["value"] == 0.5
    assert budget["conflicting"]


def test_distinct_content_responsibilities_are_scored_independently():
    result = analyse_request("Build a website. The client will provide photos. You will write copy.")
    decisions = result["clarity_score"]["categories"]["Responsibilities"]["decisions"]
    assert sorted(item["value"] for item in decisions) == [0, 1, 1]
    assert not any(item["conflicting"] for item in decisions)


def test_repeated_feature_variants_share_one_confirmed_decision():
    result = analyse_request("Add online payment. Add online payments.")
    [feature] = result["clarity_score"]["categories"]["Functional requirements"]["decisions"]
    assert feature["status"] == "Confirmed"
    assert feature["value"] == 1


@pytest.mark.parametrize(
    "blocked",
    [{"eligible_for_clarity": False}, {"evidence_verification": {"status": "Invalid"}}],
)
def test_invalid_evidence_contributes_zero_and_stays_in_denominator(blocked):
    category = "Functional requirements"
    result = calculate_clarity_score([
        decision(category, "Confirmed", "online payments"),
        decision(category, "Unclear", "file upload", **blocked),
    ])
    breakdown = result["categories"][category]
    assert len(breakdown["decisions"]) == 2
    assert [item["value"] for item in breakdown["decisions"]] == [0, 1]
    assert breakdown["contribution"] == 10
    assert breakdown["status_counts"] == {"Confirmed": 1, "Unclear": 1, "Missing": 0}


def test_invalid_duplicate_cannot_add_credit_to_the_same_decision():
    category = "Functional requirements"
    result = calculate_clarity_score([
        decision(category, "Unclear", "online payments"),
        decision(category, "Confirmed", "online payments", eligible_for_clarity=False),
    ])
    [item] = result["categories"][category]["decisions"]
    assert item["value"] == 0.5


def test_confirmed_exclusion_scores_its_decision_and_leaves_main_functionality_open():
    result = analyse_request("Build a website. I do not need online payments.")
    evidence = next(row for row in result["requirements"] if row["description"] == "online payments")
    assert evidence["status"] == "Confirmed"
    assert evidence["polarity"] == "exclusion"
    category = result["clarity_score"]["categories"]["Functional requirements"]
    assert sorted(item["value"] for item in category["decisions"]) == [0, 1]
    assert category["contribution"] == 10


@pytest.mark.parametrize(
    ("deadline_status", "expected", "recommendation"),
    [
        ("Missing", 55, "Major clarification required."),
        ("Unclear", 60, "Continue resolving remaining gaps."),
        ("Confirmed", 65, "Continue resolving remaining gaps."),
    ],
)
def test_threshold_boundaries(deadline_status, expected, recommendation):
    result = calculate_clarity_score([
        decision("Project objective", "Confirmed"),
        decision("Scope and deliverables", "Confirmed"),
        decision("Functional requirements", "Unclear"),
        decision("Budget", "Unclear"),
        decision("Deadline", deadline_status),
    ])
    assert result["overall_percentage"] == expected
    assert result["threshold_percentage"] == 60
    assert result["recommendation"] == recommendation


def test_threshold_uses_unrounded_overall_score():
    requirements = [
        decision("Project objective", "Confirmed"),
        decision("Scope and deliverables", "Confirmed"),
        decision("Functional requirements", "Unclear"),
    ]
    requirements.extend(decision("Budget", "Confirmed", f"Decision {index}") for index in range(1000))
    requirements.append(decision("Budget", "Unclear", "One unresolved decision"))
    result = calculate_clarity_score(requirements)
    assert result["overall_percentage"] == 60
    assert result["recommendation"] == "Major clarification required."


def test_all_single_decision_status_combinations_stay_in_bounds():
    for statuses in product(("Confirmed", "Unclear", "Missing"), repeat=7):
        result = calculate_clarity_score([
            decision(category, status) for category, status in zip(WEIGHTS, statuses)
        ])
        assert 0 <= result["overall_percentage"] <= 100


def test_actual_restaurant_analysis_and_verified_evidence():
    text = "Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP."
    analysis = analyse_request(text)
    result = analysis["clarity_score"]
    assert result == calculate_clarity_score(analysis["requirements"])
    assert json.loads(json.dumps(result)) == result
    assert result["overall_percentage"] == 56.25
    assert [item["contribution"] for item in result["categories"].values()] == [15, 6.25, 20, 5, 10, 0, 0]
    assert result["status_counts"] == {"Confirmed": 3, "Unclear": 2, "Missing": 4}

    budget = next(row for row in analysis["requirements"] if row["category"] == "Budget")
    invalid = verify_requirement({**budget, "quotation": "₹25,000"}, {analysis["source_id"]: text})
    result = calculate_clarity_score([
        invalid if row is budget else row for row in analysis["requirements"]
    ])
    assert result["overall_percentage"] == 46.25
    assert len(result["categories"]["Budget"]["decisions"]) == 1


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Budget is Rs. 15,000, maybe Rs. 20,000.", "Budget"),
        ("Budget is Rs. 15,000 or maybe Rs. 20,000.", "Budget"),
        ("Deliver by 2026-12-20, maybe by 2026-12-25.", "Deadline"),
    ],
)
def test_hedged_alternative_values_prevent_full_clarity_credit(text, category):
    result = analyse_request(text)["clarity_score"]["categories"][category]
    [item] = result["decisions"]
    assert item["status"] == "Unclear"
    assert item["value"] == 0.5
    assert item["conflicting"]
    assert result["clarity"] == 0.5
