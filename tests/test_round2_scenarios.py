"""Synthetic client requests with manually specified behavioural expectations."""

import pytest

from app import app


# Revised gate policy: S04/S23 omit a project deadline, S06 has a tentative
# extra feature alongside confirmed core functionality, and S08/S12/S21
# leave provider selection open. Those open decisions are still reviewed.
SCENARIOS = [
    ("S01", "Build a restaurant website with a homepage and contact form. We will provide the content. Deliver within three weeks.",
     "website", "Passed", [("contact form", "Confirmed", "inclusion")], (), None),
    ("S02", "Build an inventory app with user login and source code. Deliver within three weeks.",
     "software", "Passed", [("source code", "Confirmed", "inclusion")], (), None),
    ("S03", "Could you make something simple and attractive for us? I need it quickly.",
     None, "Not passed", [("simple", "Unclear", "inclusion"), ("quickly", "Unclear", "inclusion")], (), None),
    ("S04", "Build a school website with a homepage and contact form. We will provide the content.",
     "website", "Passed", [("Budget amount", "Missing", None), ("Delivery date or duration", "Missing", None)], (), None),
    ("S05", "Build a restaurant website with a homepage and contact form. We do not need online payments. We will provide the content. Deliver within two weeks.",
     "website", "Passed", [("online payments", "Confirmed", "exclusion")], ("online payments",), None),
    ("S06", "Build a business website with a homepage and a contact form. Maybe add user login. We will provide the content. Deliver within three weeks.",
     "website", "Passed", [("user login", "Unclear", "inclusion")], ("user login",), None),
    ("S07", "Build a restaurant website. Add online payments. Do not add online payments.",
     "website", "Not passed", [("online payments", "Unclear", "inclusion"), ("online payments", "Unclear", "exclusion")], ("online payments",), None),
    ("S08", "Build an inventory app. Add online payment. Add online payments.",
     "software", "Passed", [("online payment", "Confirmed", "inclusion"), ("online payments", "Confirmed", "inclusion")], (), None),
    ("S09", "Build an inventory app with user login, a search bar and email notifications. Include source code. Deliver by 2026-12-20.",
     "software", "Passed", [("user login", "Confirmed", "inclusion"), ("search bar", "Confirmed", "inclusion"), ("email notifications", "Confirmed", "inclusion")], (), None),
    ("S10", "Build a restaurant website with a homepage and online table booking. Staff approve each booking. The client will provide the content. Deliver within two weeks.",
     "website", "Passed", [("Staff approve each booking", "Confirmed", "inclusion")], (), None),
    ("S11", "Build a business website with a homepage and online payments. Use Stripe for online payments. The client will provide the content. Deliver within two weeks.",
     "website", "Passed", [("Use Stripe for online payments", "Confirmed", "inclusion")], (), None),
    ("S12", "Build a business website with a homepage and online payments. The client will provide the content. Deliver within two weeks.",
     "website", "Passed", [("online payments", "Confirmed", "inclusion")], (), None),
    ("S13", "Automate our customer handover using a physical kiosk with rotating QR cards.",
     None, "Not passed", [], (), "physical kiosk"),
    ("S14", "Build a restaurant website and an inventory app with user login.",
     None, "Not passed", [("restaurant website", "Confirmed", "inclusion"), ("inventory app", "Confirmed", "inclusion")], (), None),
    ("S15", "  🍽️ Build a modern restaurant website with online table booking. My budget is ₹15,000. I need it ASAP.\r\n ",
     "website", "Not passed", [("₹15,000", "Confirmed", "inclusion"), ("ASAP", "Unclear", "inclusion")], (), None),
    ("S16", "Build a business website with a homepage. Translate product labels into braille.",
     "website", "Not passed", [], (), "Translate product labels into braille"),
    ("S17", "Build a portfolio website. Budget: EUR 2,500.50. Deadline is TBD.",
     "website", "Not passed", [("EUR 2,500.50", "Confirmed", "inclusion"), ("Deadline is TBD", "Unclear", "inclusion")], (), None),
    ("S18", "Build a booking app with online booking. Include documentation. Deliver by 2026-12-20. Deliver by 2026-12-22.",
     "software", "Not passed", [("by 2026-12-20", "Confirmed", "inclusion"), ("by 2026-12-22", "Confirmed", "inclusion")], (), None),
    ("S19", "Build a school website with three pages, user login and a contact form. We will provide the content. Deliver within four weeks.",
     "website", "Not passed", [("three pages", "Confirmed", "inclusion")], ("three pages",), None),
    ("S20", "Build a restaurant website with a homepage and online table booking. Staff approve each booking. Bookings are automatically confirmed. We will provide the content. Deliver within three weeks.",
     "website", "Not passed", [("Bookings are automatically confirmed", "Confirmed", "inclusion")], (), None),
    ("S21", "Build a business website with a homepage and online payments. Customers pay $10 per booking. The client will provide the content. Deliver within three weeks.",
     "website", "Passed", [("Budget amount", "Missing", None)], (), "$10 per booking"),
    ("S22", "Build a restaurant website. We do not need online payments or a contact form.",
     "website", "Not passed", [("online payments", "Confirmed", "exclusion"), ("contact form", "Confirmed", "exclusion")], ("online payments", "contact form"), None),
    ("S23", "Build a restaurant website with a homepage and contact form. The client will provide the content. Customers pay within two days.",
     "website", "Passed", [("Delivery date or duration", "Missing", None)], (), "Customers pay within two days"),
    ("S24", "Build a business website with a homepage, contact form and online table booking. We will provide the content. You will handle hosting. Deliver within three weeks. Budget is $5,000. Acceptance criteria: pages load in 2 seconds.",
     "website", "Not passed", [("online table booking", "Confirmed", "inclusion")], (), None),
]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[case[0] for case in SCENARIOS])
def test_labelled_round2_scenario(scenario):
    case_id, request, project_type, gate_status, expected_rows, excluded, review_text = scenario
    with app.test_client() as client:
        response = client.post("/api/analyse", json={"request": request})
    assert response.status_code == 200
    result = response.get_json()
    gate = result["critical_gate"]
    assert result["original_request"] == request
    assert sum(result["clarity_score"]["category_weights"].values()) == 100
    assert 0 <= result["clarity_score"]["overall_percentage"] <= 100
    assert gate["project_type"] == project_type
    assert gate["status"] == gate_status
    if project_type is None:
        assert gate["requires_manual_review"]
    rows = result["requirements"]
    assert set(expected_rows) <= {(row["description"], row["status"], row["polarity"]) for row in rows}
    for row in rows:
        if row["status"] in {"Confirmed", "Unclear"}:
            assert row["evidence_verification"]["status"] == "Verified"
            assert request[row["start"]:row["end"]] == row["quotation"]
    checklist = [item["description"] for item in result["deliverables_checklist"]]
    assert not set(excluded).intersection(checklist)
    if review_text:
        assert any(review_text in item["quotation"] and "manual review" in item["status"]
                   for item in result["manual_review"])
    if case_id == "S08":
        assert len(result["clarity_score"]["categories"]["Functional requirements"]["decisions"]) == 1
        assert sum(item.startswith("online payment") for item in checklist) == 1
    if case_id in {"S12", "S24"}:
        key = "payment_provider" if case_id == "S12" else "booking_workflow"
        assert key in {item["decision_id"] for item in result["clarifications"]["all_questions"]}
    if case_id == "S24":
        assert result["clarity_score"]["overall_percentage"] == 100
