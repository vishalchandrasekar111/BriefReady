"""Expected outcomes specified before running the generalisation."""

from datetime import date

import pytest

from engine.extractor import analyse_request
from engine.clarification_updates import replay_clarifications

TODAY = date(2026, 12, 11)
FEATURES = "Build a portfolio website with a contact form. "
DEADLINES = [
    ("30 December", "specified", "Unclear"),
    ("December 30", "specified", "Unclear"),
    ("30 Dec 2026", "specified", "Confirmed"),
    ("December 30, 2026", "specified", "Confirmed"),
    ("30/12/2026", "specified", "Confirmed"),
    ("12/30/2026", "specified", "Confirmed"),
    ("30-12-2026", "specified", "Confirmed"),
    ("9-20-2027", "specified", "Confirmed"),
    ("9-20-2026", "specified", "Unclear"),
    ("9-20-1026", "specified", "Unclear"),
    ("2026-12-30", "specified", "Confirmed"),
    ("30th December", "specified", "Unclear"),
    ("30.12.2026", "specified", "Confirmed"),
    ("03/04/2027", "specified", "Unclear"),
    ("31/02/2027", "specified", "Unclear"),
    ("within 10 days", "duration", "Confirmed"),
    ("with 10 days", "duration", "Unclear"),
    ("in 10 days", "duration", "Confirmed"),
    ("10 days", "duration", "Confirmed"),
    ("within two weeks", "duration", "Confirmed"),
    ("2 weeks", "duration", "Confirmed"),
    ("Two months", "duration", "Confirmed"),
    ("2 months", "duration", "Confirmed"),
    ("One month", "duration", "Confirmed"),
    ("A week", "duration", "Confirmed"),
    ("Tomorrow", "relative", "Unclear"),
    ("Next Friday", "relative", "Unclear"),
    ("Next week", "relative", "Unclear"),
    ("End of this month", "relative", "Unclear"),
    ("Before next month", "relative", "Unclear"),
    ("By the end of December", "approximate", "Unclear"),
    ("ASAP", "urgency", "Unclear"),
    ("urgently", "urgency", "Unclear"),
]


@pytest.mark.parametrize("wording,kind,status", DEADLINES)
def test_deadline_extraction_and_approved_answer_agree(wording, kind, status):
    text = FEATURES + "Deadline: " + wording + "."
    analysis = analyse_request(text, today=lambda: TODAY)
    row, = [r for r in analysis["requirements"] if r.get("requirement_kind") == "deadline"]
    assert (row["deadline_kind"], row["status"]) == (kind, status)
    assert wording in row["quotation"] and text[row["start"]:row["end"]] == row["quotation"]
    result = replay_clarifications(FEATURES, [], {
        "decision_id": "delivery_deadline", "action": "answer", "answer": wording, "client_approved": True,
    }, today=lambda: TODAY)
    assert result["clarification_history"][0]["outcome"] == status


@pytest.mark.parametrize("phrase", [
    "Customers pay within 10 days.", "Subscription lasts two months.",
    "Shipping takes 10 days.", "Maintenance covers 2 months.",
    "Products expire on 30.12.2026.", "Guests book tables by 30 Dec 2026.",
])
def test_operational_time_is_never_a_project_deadline(phrase):
    result = analyse_request(FEATURES + phrase)
    assert not any(r.get("requirement_kind") == "deadline" for r in result["requirements"])


def test_timing_and_design_are_visible_without_inventing_specificity():
    result = analyse_request("Build a modern restaurant website. I need it with 30 december.")
    assert "Design preference: modern" in result["project_brief_text"]
    assert "with 30 december" in result["project_brief_text"]
    assert "Year: To be confirmed" in result["project_brief_text"]
    assert "with 30 december" in result["updated_request_text"]
    assert "Hosting responsibility" not in result["updated_request_text"]


def test_signed_off_optional_page_answer_does_not_add_a_blocker():
    result = replay_clarifications(FEATURES, [], {
        "decision_id": "page_scope", "action": "answer", "answer": "Home and Contact", "client_approved": True,
    })
    assert result["critical_gate"]["status"] == "Passed"
    assert not any(r["status"] == "Unresolved" for r in result["critical_gate"]["decisions"])


def test_concrete_date_is_not_overridden_by_urgency():
    result = analyse_request(FEATURES + "Delivery urgently, by 2026-12-30.", today=lambda: TODAY)
    assert result["clarity_score"]["categories"]["Deadline"]["clarity"] == 1
    assert "delivery_deadline" not in {q["decision_id"] for q in result["clarifications"]["all_questions"]}


def test_bounded_deadline_answer_containing_alternatives_stays_unclear():
    result = replay_clarifications(FEATURES, [], {
        "decision_id": "delivery_deadline", "action": "answer",
        "answer": "Tomorrow or 30 December 2026", "client_approved": True,
    }, today=lambda: TODAY)
    assert result["clarification_history"][0]["outcome"] == "Unclear"


def test_project_deadline_survives_nearby_operational_dates():
    text = FEATURES + "Deliver by 30 Dec 2026, payment deadline is 31 Dec 2026."
    row, = [r for r in analyse_request(text, today=lambda: TODAY)["requirements"]
            if r.get("requirement_kind") == "deadline"]
    assert row["quotation"] == "by 30 Dec 2026" and row["status"] == "Confirmed"


def test_explicit_start_anchor_is_retained_without_inventing_a_calendar_date():
    text = FEATURES + "Deliver within 10 days from project kickoff."
    row, = [r for r in analyse_request(text, today=lambda: TODAY)["requirements"]
            if r.get("requirement_kind") == "deadline"]
    assert row["quotation"] == "within 10 days from project kickoff"
    assert row["decision_value"] == "10 day from project kickoff"
