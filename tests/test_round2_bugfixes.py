"""Regression tests for Round 2 bug fixes."""

from datetime import date, datetime, timezone

import pytest

import app as server
import engine.clarification_updates as clarification_updates
from engine.clarification_updates import ClarificationError, replay_clarifications, restore_analysis
from engine.extractor import analyse_request


# --- Bug 1: Budget phrasings ---


@pytest.mark.parametrize(
    ("text", "expected_desc", "expected_quote", "expected_status"),
    [
        ("My budget is 15,000 rupees", "15,000 rupees", "15,000 rupees", "Confirmed"),
        ("budget 1.5 lakh", "1.5 lakh", "1.5 lakh", "Confirmed"),
        ("Build a website for 15000 INR", "15000 INR", "15000 INR", "Confirmed"),
        (
            "I can spend around fifty thousand rupees",
            "fifty thousand rupees",
            "around fifty thousand rupees",
            "Unclear",
        ),
    ],
)
def test_bug1_budget_phrasings_detected_with_exact_offsets(
    text, expected_desc, expected_quote, expected_status
):
    result = analyse_request(text)
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["description"] == expected_desc
    assert budget["quotation"] == expected_quote
    assert budget["status"] == expected_status
    assert budget["polarity"] == "inclusion"
    assert budget["evidence_verification"]["status"] == "Verified"
    assert text[budget["start"]:budget["end"]] == expected_quote


@pytest.mark.parametrize(
    "text",
    [
        "Build a website with hosting costing 3000 INR.",
        "Build a website. Customers pay 500 rupees per booking.",
        "Build a website for 1.5 lakh users.",
    ],
)
def test_bug1_non_budget_amounts_are_not_treated_as_project_budget(text):
    result = analyse_request(text)
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["status"] == "Missing"


# --- Bug 2: Past and ambiguous dates ---


FIXED_TODAY = lambda: date(2026, 12, 11)
DEADLINE_REQUEST = "Build a restaurant website with a homepage and contact form."


def _deadline_answer(text):
    return {
        "action": "answer",
        "decision_id": "delivery_deadline",
        "answer": text,
        "client_approved": True,
    }


def test_bug2_past_deadline_is_unclear_with_reason():
    result = replay_clarifications(
        DEADLINE_REQUEST, [], _deadline_answer("2020-01-01"), today=FIXED_TODAY
    )
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert "past" in event["reason"].casefold()
    deadline = next(row for row in result["requirements"] if row.get("decision_id") == "deadline")
    assert deadline["status"] != "Confirmed"


def test_bug2_ambiguous_slash_date_is_unclear_asking_for_format():
    result = replay_clarifications(
        DEADLINE_REQUEST, [], _deadline_answer("03/04/2026"), today=FIXED_TODAY
    )
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert "format" in event["reason"].casefold() or "dd/mm" in event["reason"].casefold()


@pytest.mark.parametrize(
    "valid_answer",
    ["20/12/2026", "12/20/2026", "2026-12-20", "20 December 2026", "in 2 weeks", "10 days"],
)
def test_bug2_unambiguous_future_and_duration_deadlines_remain_confirmed(valid_answer):
    result = replay_clarifications(
        DEADLINE_REQUEST, [], _deadline_answer(valid_answer), today=FIXED_TODAY
    )
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Confirmed"
    deadline = next(row for row in result["requirements"] if row.get("decision_id") == "deadline")
    assert deadline["status"] == "Confirmed"


# --- Bug 3: Natural page-list answers ---


@pytest.mark.parametrize("page_answer", ["Home, menu, contact", "Home / Menu / Book"])
def test_bug3_natural_page_list_answers_confirm_with_exact_evidence(page_answer):
    request = "Build a restaurant website. My budget is ₹15,000."
    update = {
        "action": "answer",
        "decision_id": "page_scope",
        "answer": page_answer,
        "client_approved": True,
    }
    result = replay_clarifications(request, [], update)
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Confirmed"
    page_row = next(
        row for row in result["requirements"] if row.get("clarification_decision_id") == "page_scope"
    )
    assert page_row["status"] == "Confirmed"
    source = result["sources"][page_row["source_id"]]
    assert source[page_row["start"]:page_row["end"]] == page_answer
    assert page_row["evidence_verification"]["status"] == "Verified"
    gate_page = next(
        d for d in result["critical_gate"]["decisions"] if d["decision_id"] == "page_scope"
    )
    assert gate_page["status"] == "Resolved"


@pytest.mark.parametrize("bad_answer", ["yes", "5 pages", "some pages"])
def test_bug3_vague_or_count_only_page_answers_stay_unclear(bad_answer):
    request = "Build a restaurant website. My budget is ₹15,000."
    update = {
        "action": "answer",
        "decision_id": "page_scope",
        "answer": bad_answer,
        "client_approved": True,
    }
    result = replay_clarifications(request, [], update)
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert "page_scope" not in {d["decision_id"] for d in result["critical_gate"]["decisions"]}
    assert any(q["decision_id"] == "page_scope" for q in result["clarifications"]["all_questions"])


# --- Bug 4: Critical gate status when no project type is detected ---


def test_bug4_unknown_project_type_reports_explicit_unevaluable_gate_status():
    text = "I need login and a search bar by 31 December 2026, budget 10000 INR"
    result = analyse_request(text)
    gate = result["critical_gate"]
    assert gate["project_type"] is None
    assert gate["requires_manual_review"] is True
    assert gate["status"] == "Not passed"
    assert "cannot evaluate" in gate["status_label"].casefold()
    assert "project type unknown" in gate["status_label"].casefold()
    assert "passed" not in gate["status_label"].casefold()
    assert "website" in gate["recommendation"].casefold()
    assert "software" in gate["recommendation"].casefold()


def test_bug4_known_project_type_keeps_existing_status_label():
    gate = analyse_request(
        "Build a restaurant website with a homepage and contact form. "
        "We will provide the content. Deliver within three weeks."
    )["critical_gate"]
    assert gate["status"] == "Passed"
    assert gate["status_label"] == "Passed"


# --- Bug 5: Manual-review span swallows nearby matched context words ---


def test_bug5_manual_review_span_excludes_trailing_matched_budget_context():
    text = "Need a portfolio website with embossed QR panels, budget 20k INR"
    result = analyse_request(text)
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["description"] == "20k INR"
    assert budget["status"] == "Confirmed"
    assert text[budget["start"]:budget["end"]] == budget["quotation"] == "20k INR"

    assert len(result["manual_review"]) == 1
    review = result["manual_review"][0]
    assert review["quotation"] == "with embossed QR panels"
    assert "budget" not in review["quotation"].casefold()
    assert text[review["start"]:review["end"]] == review["quotation"]


# --- Round 2 follow-up pass: Replay determinism, yearless dates, trailing budget ---


def test_followup_1_replay_determinism_preserves_outcome_score_and_gate_after_deadline_passes():
    request = "Build a restaurant website with a homepage and contact form."
    update = _deadline_answer("2026-12-20")
    recorded = replay_clarifications(request, [], update, today=lambda: date(2026, 12, 11))
    history = [item["entry"] for item in recorded["clarification_history"]]
    assert history[0]["recorded_on"] == "2026-12-11"
    assert recorded["clarification_history"][0]["outcome"] == "Confirmed"

    restored = restore_analysis(request, history, today=lambda: date(2026, 12, 25))
    assert restored["clarification_history"][0]["outcome"] == "Confirmed"
    assert restored["clarity_score"] == recorded["clarity_score"]
    assert restored["critical_gate"] == recorded["critical_gate"]


def test_followup_1_entry_without_recorded_on_falls_back_to_today():
    request = "Build a restaurant website with a homepage and contact form."
    legacy_history = [_deadline_answer("2026-12-20")]
    restored = restore_analysis(request, legacy_history, today=lambda: date(2026, 12, 25))
    assert restored["clarification_history"][0]["outcome"] == "Unclear"
    assert "past" in restored["clarification_history"][0]["reason"].casefold()


@pytest.mark.parametrize("bad_recorded_on", ["not-a-date", "2026-02-30", "2099-01-01", 123, None])
def test_followup_1_invalid_or_future_recorded_on_returns_400_clarification_error(bad_recorded_on):
    entry = {**_deadline_answer("2026-12-20"), "recorded_on": bad_recorded_on}
    with pytest.raises(ClarificationError):
        restore_analysis(DEADLINE_REQUEST, [entry], today=FIXED_TODAY)
    with server.app.test_client() as client:
        response = client.post(
            "/api/restore", json={"request": DEADLINE_REQUEST, "history": [entry]}
        )
    assert response.status_code == 400
    assert response.get_json()["error"]


@pytest.mark.parametrize("yearless", ["Dec 1", "1 Jan"])
def test_followup_2_yearless_dates_before_today_ask_for_year_not_past(yearless):
    result = replay_clarifications(
        DEADLINE_REQUEST, [], _deadline_answer(yearless), today=FIXED_TODAY
    )
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert event["reason"] == "No year given; please include the year."


@pytest.mark.parametrize(
    ("text", "expected_quote"),
    [
        ("15 lakh budget", "15 lakh"),
        ("20k INR budget", "20k INR"),
        ("Build a website with a 20k INR budget.", "20k INR"),
    ],
)
def test_followup_3_budget_amount_followed_by_budget_detected_with_exact_quote(text, expected_quote):
    result = analyse_request(text)
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["description"] == expected_quote
    assert budget["quotation"] == expected_quote
    assert budget["status"] == "Confirmed"
    assert text[budget["start"]:budget["end"]] == expected_quote


@pytest.mark.parametrize(
    "text",
    [
        "Build a website. Hosting 3000 INR budget. Domain 500 INR.",
        "Build a website. Domain costs 800 INR.",
        "Build a website. Customers pay 500 INR per booking.",
    ],
)
def test_followup_3_hosting_domain_and_customer_payments_remain_excluded(text):
    result = analyse_request(text)
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["status"] == "Missing"


# --- GAP 1: Second amount in same clause counted as budget ---


@pytest.mark.parametrize(
    ("text", "expected_budget", "expected_review"),
    [
        (
            "Build a website, budget 20000 INR, 3000 INR for hosting",
            "20000 INR",
            "3000 INR for hosting",
        ),
        (
            "My budget is 20000 INR and hosting is 3000 INR",
            "20000 INR",
            "hosting is 3000 INR",
        ),
        (
            "Build a website. 20k INR budget, 3000 INR for hosting",
            "20k INR",
            "3000 INR for hosting",
        ),
        (
            "Build a website, budget 20000 INR, 3000 INR a month for SEO.",
            "20000 INR",
            "3000 INR a month for SEO",
        ),
        (
            "Budget 15000 INR. Hosting 3000 INR.",
            "15000 INR",
            "Hosting 3000 INR",
        ),
        (
            "Customers pay 500 INR per booking. Budget is 15000 INR",
            "15000 INR",
            "Customers pay 500 INR per booking",
        ),
    ],
)
def test_gap1_non_project_second_amount_not_counted_as_budget(text, expected_budget, expected_review):
    result = analyse_request(text)
    budgets = [row for row in result["requirements"] if row["category"] == "Budget"]
    assert len(budgets) == 1
    assert budgets[0]["status"] == "Confirmed"
    assert budgets[0]["description"] == expected_budget
    assert text[budgets[0]["start"]:budgets[0]["end"]] == budgets[0]["quotation"] == expected_budget
    assert any(expected_review in item["quotation"] for item in result["manual_review"])


def test_gap1_genuine_alternative_budgets_still_conflict():
    result = analyse_request("My budget is 20000 INR or 25000 INR")
    budgets = [row for row in result["requirements"] if row["category"] == "Budget"]
    assert [row["description"] for row in budgets] == ["20000 INR", "25000 INR"]
    [decision] = result["clarity_score"]["categories"]["Budget"]["decisions"]
    assert decision["status"] == "Unclear"
    assert decision["conflicting"] is True


# --- GAP 2: Forged recorded_on on new update is overwritten with server date ---


def test_gap2_new_update_overwrites_forged_recorded_on_with_server_date():
    forged_update = {**_deadline_answer("2026-12-20"), "recorded_on": "2020-01-01"}
    result = replay_clarifications(
        DEADLINE_REQUEST, [], forged_update, today=lambda: date(2026, 12, 11)
    )
    entry = result["clarification_history"][-1]["entry"]
    assert entry["recorded_on"] == "2026-12-11"

    with server.app.test_client() as client:
        response = client.post(
            "/api/clarify",
            json={"request": DEADLINE_REQUEST, "history": [], "update": forged_update},
        )
    assert response.status_code == 200
    api_entry = response.get_json()["clarification_history"][-1]["entry"]
    assert api_entry["recorded_on"] != "2020-01-01"


# --- GAP 3: IST timezone helper _today() ---


def test_gap3_ist_today_at_2330_utc_stamps_next_ist_day_and_restores_cleanly(monkeypatch):
    class FakeDatetime:
        @classmethod
        def now(cls, tz=None):
            utc_dt = datetime(2026, 12, 11, 23, 30, tzinfo=timezone.utc)
            return utc_dt.astimezone(tz) if tz else utc_dt

    monkeypatch.setattr(clarification_updates, "datetime", FakeDatetime)
    assert clarification_updates._today() == date(2026, 12, 12)

    with server.app.test_client() as client:
        clarified = client.post(
            "/api/clarify",
            json={"request": DEADLINE_REQUEST, "history": [], "update": _deadline_answer("2026-12-20")},
        )
        assert clarified.status_code == 200
        history = [item["entry"] for item in clarified.get_json()["clarification_history"]]
        assert history[0]["recorded_on"] == "2026-12-12"

        restored = client.post(
            "/api/restore",
            json={"request": DEADLINE_REQUEST, "history": history},
        )
        assert restored.status_code == 200
        assert restored.get_json()["clarification_history"][0]["outcome"] == "Confirmed"


# --- GAP 4: Extended page whitelist ---


@pytest.mark.parametrize("page_answer", ["Home, menu, testimonials", "Home, our story, reservations"])
def test_gap4_extended_page_whitelist_confirms_with_exact_evidence(page_answer):
    request = "Build a restaurant website. My budget is ₹15,000."
    update = {
        "action": "answer",
        "decision_id": "page_scope",
        "answer": page_answer,
        "client_approved": True,
    }
    result = replay_clarifications(request, [], update)
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Confirmed"
    page_row = next(
        row for row in result["requirements"] if row.get("clarification_decision_id") == "page_scope"
    )
    assert page_row["status"] == "Confirmed"
    source = result["sources"][page_row["source_id"]]
    assert source[page_row["start"]:page_row["end"]] == page_answer


@pytest.mark.parametrize(
    "bad_answer",
    ["Home, blah, contact", "Home, home", "No home, menu", "yes", "some pages", "5 pages"],
)
def test_gap4_unknown_duplicate_negated_and_vague_page_answers_stay_unclear(bad_answer):
    request = "Build a restaurant website. My budget is ₹15,000."
    update = {
        "action": "answer",
        "decision_id": "page_scope",
        "answer": bad_answer,
        "client_approved": True,
    }
    result = replay_clarifications(request, [], update)
    assert result["clarification_history"][-1]["outcome"] == "Unclear"
