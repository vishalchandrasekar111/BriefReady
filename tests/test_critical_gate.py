import json

import pytest

from engine import extractor
from engine.clarity_score import calculate_clarity_score
from engine.critical_gate import evaluate_critical_gate
from engine.evidence import verify_requirement
from engine.extractor import analyse_request


WEBSITE = (
    "Build a restaurant website with a homepage and a contact form. "
    "The client will provide the content. Deliver within three weeks."
)
RESTAURANT = (
    "Build a modern restaurant website with online table booking. "
    "My budget is ₹15,000. I need it ASAP."
)


def by_id(gate):
    return {item["decision_id"]: item for item in gate["decisions"]}


def test_website_passes_with_all_critical_decisions_and_noncritical_gaps():
    result = analyse_request(WEBSITE)
    gate = result["critical_gate"]
    assert gate["status"] == "Passed"
    assert gate["project_type"] == "website"
    assert gate["total_applicable"] == gate["resolved_count"] == 5
    assert gate["unresolved_count"] == 0
    assert all(item["supporting_requirement_ids"] for item in gate["decisions"])
    assert {row["decision_id"] for row in result["requirements"] if row["status"] == "Missing"} == {
        "budget", "hosting", "acceptance"
    }
    assert json.loads(json.dumps(gate)) == gate


def test_software_profile_uses_deliverables_instead_of_website_decisions():
    gate = analyse_request(
        "Build an inventory app with user login and source code. Deliver within three weeks."
    )["critical_gate"]
    assert gate["status"] == "Passed"
    assert gate["project_type"] == "software"
    assert set(by_id(gate)) == {
        "project_scope", "software_deliverables", "main_functionality", "delivery_deadline"
    }


@pytest.mark.parametrize("text", [
    "Automate our support workflow.", "Maybe build a restaurant website.",
    "Build a restaurant website and an inventory app.",
])
def test_unknown_or_ambiguous_profile_needs_manual_review(text):
    gate = analyse_request(text)["critical_gate"]
    assert gate["status"] == "Not passed"
    assert gate["project_type"] is None
    assert gate["requires_manual_review"]
    assert gate["total_applicable"] == 0


def test_restaurant_example_lists_the_exact_open_decisions():
    result = analyse_request(RESTAURANT)
    gate = result["critical_gate"]
    assert result["clarity_score"]["overall_percentage"] == 56.25
    assert gate["status"] == "Not passed"
    assert gate["resolved_count"] == 2
    assert gate["unresolved_count"] == 2
    assert {key for key, item in by_id(gate).items() if item["status"] == "Unresolved"} == {
        "delivery_deadline", "booking_workflow"
    }
    assert {"page_scope", "content_responsibility"}.isdisjoint(by_id(gate))
    assert "not confirmed" in by_id(gate)["delivery_deadline"]["reason"]
    assert "No matching" in by_id(gate)["booking_workflow"]["reason"]


def test_generic_project_type_and_page_count_do_not_establish_specific_scope():
    gate = analyse_request("Build a website with three pages.")["critical_gate"]
    assert gate["project_type"] == "website"
    for key in ("project_scope", "page_scope"):
        assert "too general" in by_id(gate)[key]["reason"]


def test_invalid_evidence_blocks_the_critical_decision():
    analysis = analyse_request(WEBSITE)
    content = next(row for row in analysis["requirements"] if row.get("rule_id") == "content")
    invalid = verify_requirement({**content, "quotation": "fabricated"}, {"client_request": WEBSITE})
    gate = evaluate_critical_gate([invalid if row is content else row for row in analysis["requirements"]])
    assert gate["status"] == "Not passed"
    assert "invalid" in by_id(gate)["content_responsibility"]["reason"]


@pytest.mark.parametrize(("addition", "blocked"), [
    (" Deliver within two weeks.", "delivery_deadline"),
    (" We do not need a contact form.", "main_functionality"),
    (" You will provide the content.", "content_responsibility"),
])
def test_detects_contradictions(addition, blocked):
    gate = analyse_request(WEBSITE + addition)["critical_gate"]
    assert gate["status"] == "Not passed"
    assert "contradiction" in by_id(gate)[blocked]["reason"]


def test_different_content_assets_can_have_different_owners():
    gate = analyse_request(
        WEBSITE.replace("the content", "photos") + " You will write copy."
    )["critical_gate"]
    assert gate["status"] == "Passed"


def test_confirming_one_feature_or_page_does_not_resolve_other_open_items():
    result = analyse_request(WEBSITE + " Maybe add user login. Possibly add a menu page.")
    gate = result["critical_gate"]
    assert by_id(gate)["main_functionality"]["status"] == "Resolved"
    assert by_id(gate)["page_scope"]["status"] == "Unresolved"
    assert len(by_id(gate)["page_scope"]["supporting_requirement_ids"]) == 2
    question = next(q for q in result["clarifications"]["all_questions"] if q["decision_id"] == "main_functionality")
    assert "user login" in question["question"] and question["priority"] == "High"


def test_high_clarity_does_not_override_missing_workflow():
    result = analyse_request(
        WEBSITE + " Add online table booking. Budget: ₹15,000. "
        "You will handle hosting. Acceptance criteria: pages load in 2 seconds."
    )
    assert result["clarity_score"]["overall_percentage"] == 100
    gate = result["critical_gate"]
    assert gate["status"] == "Not passed"
    assert gate["unresolved_count"] == 1
    assert by_id(gate)["booking_workflow"]["status"] == "Unresolved"


def test_low_clarity_cannot_override_resolved_critical_decisions(monkeypatch):
    analysis = analyse_request(WEBSITE)
    rows = analysis["requirements"] + [
        {"id": f"noncritical-{index}", "description": f"Unverified design detail {index}",
         "requirement_kind": "design", "category": "Scope and deliverables",
         "status": "Unclear", "eligible_for_clarity": False}
        for index in range(3)
    ]
    assert calculate_clarity_score(rows)["overall_percentage"] < 60
    assert evaluate_critical_gate(rows) == analysis["critical_gate"]
    monkeypatch.setattr(
        extractor, "calculate_clarity_score",
        lambda rows: {**analysis["clarity_score"], "overall_percentage": 0},
    )
    assert analyse_request(WEBSITE)["critical_gate"] == analysis["critical_gate"]


def test_confirmed_exclusion_resolves_only_its_feature_specific_decision():
    text = WEBSITE + " We do not need online payments."
    result = analyse_request(text)
    gate = result["critical_gate"]
    assert gate["status"] == "Passed"
    provider = by_id(gate)["payment_provider"]
    assert provider["status"] == "Resolved"
    [feature_id] = provider["supporting_requirement_ids"]
    assert next(row["polarity"] for row in result["requirements"] if row["id"] == feature_id) == "exclusion"
    excluded_only = analyse_request(text.replace(" and a contact form", ""))["critical_gate"]
    assert by_id(excluded_only)["payment_provider"]["status"] == "Resolved"
    assert by_id(excluded_only)["main_functionality"]["status"] == "Unresolved"


def test_feature_details_can_resolve_multiple_applicable_decisions():
    gate = analyse_request(
        WEBSITE + " Add online table booking and online payments. Staff approve each booking. "
        "Use Stripe for online payments."
    )["critical_gate"]
    assert gate["status"] == "Passed"
    assert gate["total_applicable"] == 7
    assert by_id(gate)["booking_workflow"]["status"] == "Resolved"
    assert by_id(gate)["payment_provider"]["status"] == "Resolved"


def test_stripe_integration_can_establish_the_provider():
    gate = analyse_request(WEBSITE + " Add online payments and Stripe integration.")["critical_gate"]
    assert gate["status"] == "Passed"
    assert by_id(gate)["payment_provider"]["status"] == "Resolved"


def test_conflicting_workflow_details_block_the_gate():
    gate = analyse_request(
        WEBSITE + " Add online table booking. Staff approve each booking. Bookings are automatically confirmed."
    )["critical_gate"]
    assert gate["status"] == "Not passed"
    assert "contradiction" in by_id(gate)["booking_workflow"]["reason"]


@pytest.mark.parametrize(("confirmed", "answer", "expected"), [
    (True, "2026-12-18", "Resolved"), (False, "2026-12-18", "Unresolved"),
    (True, "ASAP", "Unresolved"), (True, "yes", "Unresolved"),
])
def test_recorded_client_answer_must_have_provenance_and_specificity(confirmed, answer, expected):
    rows = [row for row in analyse_request(WEBSITE)["requirements"] if row.get("decision_id") != "deadline"]
    rows.append({
        "id": "reply-deadline",
        "decision_id": "deadline",
        "status": "Confirmed",
        "polarity": "inclusion",
        "client_confirmation": {"confirmed": confirmed, "source_id": "client-reply-1", "answer": answer},
    })
    assert by_id(evaluate_critical_gate(rows))["delivery_deadline"]["status"] == expected


def test_excluded_provider_does_not_conflict_with_selected_provider_or_resolve_alone():
    passed = analyse_request(
        WEBSITE + " Add online payments. No Stripe, use PayPal for online payments."
    )["critical_gate"]
    assert passed["status"] == "Passed"
    assert by_id(passed)["payment_provider"]["status"] == "Resolved"

    excluded_only = analyse_request(
        WEBSITE + " Add online payments, actually skip Razorpay."
    )["critical_gate"]
    assert excluded_only["status"] == "Not passed"
    assert by_id(excluded_only)["payment_provider"]["status"] == "Unresolved"

    contradiction = analyse_request(
        WEBSITE + " Use Stripe for online payments, actually skip Stripe."
    )["critical_gate"]
    assert contradiction["status"] == "Not passed"
    assert by_id(contradiction)["payment_provider"]["status"] == "Unresolved"


def test_confirmed_automatically_wording_triggers_workflow_contradiction():
    gate = analyse_request(
        WEBSITE + " Add online table booking. Staff approve each booking. Bookings are confirmed automatically."
    )["critical_gate"]
    assert gate["status"] == "Not passed"
    assert "contradiction" in by_id(gate)["booking_workflow"]["reason"]
