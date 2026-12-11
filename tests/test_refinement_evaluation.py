"""Synthetic refinement cases with hand-written expectations established before replay."""

import pytest

from engine.extractor import analyse_request


# request, confirmed inclusions, required open question IDs, exclusions, all critical blocker IDs
CASES = (
    ("Build a portfolio website with a contact form.", ("portfolio website", "contact form"), ("page_scope", "delivery_deadline"), (), ()),
    ("Build an inventory app with user login and source code.", ("inventory app", "user login", "source code"), ("budget",), (), ()),
    ("Build something attractive ASAP.", (), ("project_type", "delivery_deadline"), (), ("project_type",)),
    ("Build a school website with a homepage. I need it with 30 december.", ("school website", "homepage"), ("delivery_deadline",), (), ("main_functionality", "delivery_deadline")),
    ("Build a hotel website with a reservation system. Bookings are confirmed automatically based on availability.", ("hotel website", "reservation system", "Bookings are confirmed automatically"), ("content_responsibility",), (), ()),
    ("Build a corporate website with a payment facility.", ("corporate website", "payment facility"), ("payment_provider",), (), ()),
    ("Build a corporate website with a payment gateway. Use any suitable payment provider.", ("corporate website", "payment gateway", "Use any suitable payment provider"), (), (), ()),
    ("Build a restaurant website. The website needs email notifications.", ("restaurant website", "email notifications"), ("page_scope",), (), ()),
    ("Build a restaurant website and an inventory app with user login.", ("restaurant website", "inventory app", "user login"), ("project_type",), (), ("project_type",)),
    ("Build a portfolio website with a contact form. Maybe add user login.", ("portfolio website", "contact form"), ("main_functionality",), (), ()),
    ("Build a portfolio website with a contact form. Exclude online payments and user login.", ("portfolio website", "contact form"), ("delivery_deadline",), ("online payments", "user login"), ()),
    ("Build a business website with a homepage and contact form. Delivery deadline is 04/05/2026.", ("business website", "homepage", "contact form"), ("delivery_deadline",), (), ("delivery_deadline",)),
    ("Build a personal website with a contact form. Deliver by 30/02/2026.", ("personal website", "contact form"), ("delivery_deadline",), (), ("delivery_deadline",)),
    ("Build a nonprofit website with email notifications. Complete within two weeks.", ("nonprofit website", "email notifications", "within two weeks"), ("page_scope",), (), ()),
    ("Build a marketing website with a contact form. Need it next Friday.", ("marketing website", "contact form"), ("delivery_deadline",), (), ("delivery_deadline",)),
    ("Build a company website with a contact form. Customers pay by Dec 30. Subscriptions renew in two weeks.", ("company website", "contact form"), ("delivery_deadline",), (), ()),
    ("Build a portfolio website with a contact form. You can decide the page structure. Choose a suitable technology stack.", ("portfolio website", "contact form", "You can decide the page structure", "Choose a suitable technology stack"), (), (), ()),
    ("Build a business website with Home, About and Contact pages and a contact form. We will provide text and images.", ("business website", "Home, About and Contact pages", "contact form", "We will provide text and images"), ("hosting",), (), ()),
    ("Build a school website with a contact form. The website must work on mobile and desktop.", ("school website", "contact form", "website must work on mobile and desktop"), ("page_scope",), (), ()),
    ("\U0001f37d Build a restaurant website. Add online payments. No online payments. Budget is \u20b915,000 or \u20b920,000.", ("restaurant website",), ("budget", "main_functionality"), (), ("main_functionality", "budget")),
)


def assessed(case):
    request, expected_confirmed, expected_open, expected_exclusions, expected_blockers = case
    result = analyse_request(request)
    brief = result["project_brief"]
    confirmed = {r["description"] for cat in brief["categories"].values() for r in cat["confirmed_requirements"]}
    exclusions = {r["description"] for r in brief["confirmed_exclusions"]}
    open_questions = {q["decision_id"] for q in result["clarifications"]["all_questions"]}
    gate = result["critical_gate"]
    blockers = {r["decision_id"] for r in gate["decisions"] if r["status"] == "Unresolved"}
    if gate["requires_manual_review"]:
        blockers.add("project_type")
    return result, confirmed, open_questions, exclusions, blockers


@pytest.mark.parametrize("case", CASES, ids=[f"R{i:02d}" for i in range(1, len(CASES) + 1)])
def test_hand_labelled_requirement_refinement(case):
    request, expected_confirmed, expected_open, expected_exclusions, expected_blockers = case
    result, confirmed, open_questions, exclusions, blockers = assessed(case)
    assert (confirmed, exclusions, blockers) == (set(expected_confirmed), set(expected_exclusions), set(expected_blockers))
    assert set(expected_open) <= open_questions
    for row in result["requirements"]:
        if row["status"] != "Missing":
            assert row["evidence_verification"]["status"] == "Verified"
            assert request[row["start"]:row["end"]] == row["quotation"]
