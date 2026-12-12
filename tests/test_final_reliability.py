from datetime import date

import pytest

from engine.extractor import analyse_request
from engine.clarification_updates import replay_clarifications, restore_analysis

CLOCK = lambda: date(2026, 12, 12)


def analyse(text):
    return analyse_request(text, today=CLOCK)


def answer(key, value, **extra):
    return {"decision_id": key, "action": "answer", "answer": value, "client_approved": True, **extra}


@pytest.mark.parametrize("key,statement,chosen,other", [
    ("budget", "Budget is ₹50,000 or ₹65,000.", "₹50,000", "₹65,000"),
    ("delivery_deadline", "Deliver by 2027-01-18. Deliver by 2027-01-25.", "2027-01-25", "2027-01-18"),
    ("payment_provider", "Use Razorpay or Stripe for online payments.", "Razorpay", "Stripe"),
])
def test_only_explicit_supersession_resolves_conflict(key, statement, chosen, other):
    text = "Build a portfolio website with online payments. " + statement
    ordinary = replay_clarifications(text, [], answer(key, chosen), today=CLOCK)
    assert ordinary["clarification_history"][-1]["outcome"] == "Conflict"
    resolved = replay_clarifications(text, [], answer(key, chosen, supersedes=True), today=CLOCK)
    assert resolved["clarification_history"][-1]["outcome"] == "Confirmed"
    assert chosen in resolved["updated_request_text"] and other not in resolved["updated_request_text"]
    assert any(other in row["quotation"] for row in resolved["historical_requirements"])
    assert restore_analysis(text, [r["entry"] for r in resolved["clarification_history"]], today=CLOCK) == resolved


@pytest.mark.parametrize("phrase", [
    "Pages: Home, About, Services and Contact",
    "Three pages: Home, Services and Contact",
    "5-page website: Home, About, Services, Gallery and Contact",
    "Page names: Home, Products and Contact",
    "The website should contain Home, Menu and Reservations pages",
])
def test_one_verified_page_list_resolves_scope(phrase):
    text = "Build a portfolio website with a contact form. " + phrase + "."
    result = analyse(text)
    rows = [r for r in result["requirements"] if r.get("requirement_kind") == "pages"]
    assert len(rows) == 1 and rows[0]["status"] == "Confirmed"
    row = rows[0]
    assert "Home" in row["description"] and text[row["start"]:row["end"]] == row["quotation"]
    assert all(q["decision_id"] != "page_scope" for q in result["clarifications"]["all_questions"])


def test_page_count_disagreement_is_unclear():
    result = analyse("Build a portfolio website with a contact form. Three pages: Home and Contact.")
    row, = [r for r in result["requirements"] if r.get("requirement_kind") == "pages"]
    assert row["status"] == "Unclear" and "count" in row["reason"]


@pytest.mark.parametrize("phrase", ["mobile application for volunteer coordination", "website for a local bike repair shop",
                                    "photography portfolio website", "website for a gym",
                                    "application for hospital appointment management"])
def test_purpose_is_kept_in_copied_request(phrase):
    result = analyse("Build a " + phrase + " with user registration.")
    assert phrase in result["updated_request_text"]


@pytest.mark.parametrize("statement,kind", [
    ("Use Razorpay or maybe PayPal.", "payment_provider"),
    ("Budget is ₹50,000 or ₹65,000.", "budget"),
    ("Deliver by January 18 or January 25.", "deadline"),
    ("Use React or Vue.", "technology"),
])
def test_exclusive_alternatives_share_one_unresolved_decision(statement, kind):
    result = analyse("Build a portfolio website with online payments. " + statement)
    rows = [r for r in result["requirements"] if r.get("requirement_kind") == kind]
    assert len(rows) == 2 and {r["status"] for r in rows} == {"Unclear"}
    assert len({r["decision_id"] for r in rows}) == 1
    assert len([q for q in result["clarifications"]["all_questions"] if q["requirement_kind"] == kind]) == 1


def test_only_meaningless_fragments_are_suppressed():
    result = analyse("Build a portfolio website. Use Stripe. The project budget is USD 400. "
                     "Launch by 2027-01-20. Offline. Multilingual. Accessibility.")
    assert {r["quotation"] for r in result["manual_review"]} == {"Offline", "Multilingual", "Accessibility"}


def test_separately_stated_count_and_list_share_one_decision():
    result = analyse("Build a portfolio website with a contact form. Three pages. Pages: Home, About and Contact.")
    decisions = result["clarity_score"]["categories"]["Scope and deliverables"]["decisions"]
    assert len(decisions) == 1
    assert not any(q["decision_id"] == "page_scope" for q in result["clarifications"]["all_questions"])


def test_inclusive_payment_methods_and_delegated_technology_are_retained():
    result = analyse("Build an online store. Customers can pay by card or UPI. The developer can choose React or Vue.")
    assert "card or UPI" in result["updated_request_text"]
    assert "The developer can choose React or Vue" in result["updated_request_text"]
    assert not any(row.get("alternative_choice") for row in result["requirements"])


def test_conflict_can_reopen_and_be_superseded_again():
    text = "Build a portfolio website with a contact form. Budget is USD 500 or USD 600."
    history = [answer("budget", "USD 500", supersedes=True), answer("budget", "USD 700")]
    resolved = replay_clarifications(text, history, answer("budget", "USD 700", supersedes=True), today=CLOCK)
    assert [event["outcome"] for event in resolved["clarification_history"]] == ["Confirmed", "Conflict", "Confirmed"]
    assert "USD 700" in resolved["updated_request_text"] and "USD 500" not in resolved["updated_request_text"]
    assert len(resolved["historical_requirements"]) == 3
    assert restore_analysis(text, [r["entry"] for r in resolved["clarification_history"]], today=CLOCK) == resolved


def test_cannot_use_supersession_without_approval_or_to_discard_exclusion():
    from engine.clarification_updates import ClarificationError
    text = "Build a portfolio website with online payments. No Stripe. Use Razorpay or PayPal."
    for update in (answer("payment_provider", "Razorpay", supersedes=True) | {"client_approved": False},
                   answer("payment_provider", "Stripe", supersedes=True)):
        with pytest.raises(ClarificationError):
            replay_clarifications(text, [], update, today=CLOCK)


def test_approved_purpose_is_retained_on_restore():
    text = "Build a mobile application with user registration."
    result = replay_clarifications(text, [], answer("project_scope", "Mobile application for volunteer coordination"), today=CLOCK)
    assert "for volunteer coordination" in result["updated_request_text"]
    assert restore_analysis(text, [r["entry"] for r in result["clarification_history"]], today=CLOCK) == result


def test_shared_page_count_scoring_does_not_drop_distinct_named_deliverables():
    result = analyse("Build a portfolio website with a contact form. Two pages. Home page. Contact page.")
    for name in ("Home page", "Contact page"):
        assert name in result["updated_request_text"]
        assert any(row["description"] == name for row in result["deliverables_checklist"])


def test_unrelated_comma_lists_are_not_pages_and_generic_references_keep_purpose():
    result = analyse("Build a website for a gym with a contact form. Home, Gallery and Contact are the venues. The website needs login.")
    assert not any(row.get("requirement_kind") == "pages" for row in result["requirements"])
    objectives = [row["description"] for row in result["requirements"] if row.get("requirement_kind") == "objective"]
    assert objectives == ["website for a gym"]

def question(result, key):
    return next(q for q in result["clarifications"]["all_questions"] if q["decision_id"] == key)


def gate(result, key):
    return next(row for row in result["critical_gate"]["decisions"] if row["decision_id"] == key)


@pytest.mark.parametrize("original_modes", [False, True])
def test_booking_supersession_is_available_and_replays(original_modes):
    text = "Build a photography portfolio website with a contact form and appointment booking."
    manual = "Staff manually review and approve each booking."
    auto = "Bookings are confirmed automatically based on availability."
    if original_modes:
        text += f" {manual} {auto}"
    history = [] if original_modes else [answer("booking_workflow", manual)]
    conflict = replay_clarifications(text, history, answer("booking_workflow", auto), today=CLOCK)
    assert conflict["clarification_history"][-1]["outcome"] == "Conflict"
    assert question(conflict, "booking_workflow")["can_supersede"]
    assert "supersedes" in conflict["clarification_history"][-1]["reason"]
    entries = [record["entry"] for record in conflict["clarification_history"]]
    fixed = replay_clarifications(text, entries, answer("booking_workflow", auto, supersedes=True), today=CLOCK)
    assert gate(fixed, "booking_workflow")["status"] == "Resolved"
    assert fixed["clarity_score"]["overall_percentage"] >= conflict["clarity_score"]["overall_percentage"]
    assert auto.rstrip(".") in fixed["updated_request_text"] and manual.rstrip(".") not in fixed["updated_request_text"]
    assert any("approve each booking" in row["quotation"] for row in fixed["historical_requirements"])
    assert restore_analysis(text, [r["entry"] for r in fixed["clarification_history"]], today=CLOCK) == fixed


def test_page_conflict_does_not_offer_or_recommend_unsupported_supersession():
    from engine.clarification_updates import ClarificationError
    text = "Build a portfolio website with three pages and a contact form."
    update = answer("page_scope", "Home, Menu, Reservations and Contact.")
    conflict = replay_clarifications(text, [], update, today=CLOCK)
    assert not question(conflict, "page_scope")["can_supersede"]
    reason = conflict["clarification_history"][-1]["reason"].casefold()
    assert "supersed" not in reason and "review" in reason
    with pytest.raises(ClarificationError):
        replay_clarifications(text, [conflict["clarification_history"][-1]["entry"]],
                              {**update, "supersedes": True}, today=CLOCK)
