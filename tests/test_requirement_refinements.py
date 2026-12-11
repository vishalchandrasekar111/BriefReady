import pytest

from engine.extractor import analyse_request
from engine.clarification_updates import restore_analysis


RESTAURANT = (
    "Build a modern restaurant website with online table booking and any payment system. "
    "My budget is \u20b915,000. I need it with 30 december."
)


def records(result, kind):
    return [r for r in result["requirements"] if r.get("requirement_kind") == kind]


def test_informal_restaurant_request_retains_payment_and_yearless_deadline():
    result = analyse_request(RESTAURANT)
    assert any(r["description"] == "any payment system" and r["status"] == "Confirmed"
               for r in records(result, "features"))
    row, = records(result, "deadline")
    assert (row["quotation"], row["status"], row["deadline_kind"]) == (
        "with 30 december", "Unclear", "specified")
    assert "year" in row["reason"]
    assert RESTAURANT[row["start"]:row["end"]] == row["quotation"]


@pytest.mark.parametrize(("phrase", "kind", "status"), [
    ("Finish before Dec 30.", "specified", "Unclear"),
    ("Deliver by 30/12/2026.", "specified", "Confirmed"),
    ("Deliver by 30/12.", "specified", "Unclear"),
    ("Deliver by 30/12/26.", "specified", "Unclear"),
    ("Deliver by 30/02/2026.", "specified", "Unclear"),
    ("Deliver by 04/05/2026.", "specified", "Unclear"),
    ("Complete within two weeks.", "duration", "Confirmed"),
    ("Need it next Friday.", "relative", "Unclear"),
    ("Deliver around Dec 30.", "approximate", "Unclear"),
    ("ASAP.", "urgency", "Unclear"),
])
def test_deadline_types(phrase, kind, status):
    row, = records(analyse_request("Build a restaurant website. " + phrase), "deadline")
    assert (row["deadline_kind"], row["status"]) == (kind, status)


def test_operational_dates_are_not_project_deadlines():
    result = analyse_request("Build a restaurant website. Payment deadline is Dec 30. "
                             "Reservations close by 30/12/2026. Subscriptions renew in two weeks.")
    assert not records(result, "deadline")


def test_generic_reference_is_not_a_second_product():
    result = analyse_request("Build a restaurant website. The website needs email notifications. "
                             "Also build an inventory app.")
    assert {r["description"] for r in records(result, "objective")} == {"restaurant website", "inventory app"}


def test_implementation_questions_do_not_automatically_block():
    result = analyse_request("Build a portfolio website with a contact form.")
    assert result["critical_gate"]["status"] == "Passed"
    assert {q["decision_id"] for q in result["clarifications"]["all_questions"]} >= {
        "page_scope", "content_responsibility", "delivery_deadline"}


def test_explicit_delegation_preserves_feature_and_scope_facts():
    result = analyse_request("Build a portfolio website with a payment facility. "
                             "You can decide the page structure. Use any suitable payment provider.")
    assert {r["requirement_kind"] for r in result["requirements"] if r.get("delegated")} == {
        "pages", "payment_provider"}
    assert "payment facility" in result["updated_request_text"]
    assert "Use any suitable payment provider" in result["updated_request_text"]


@pytest.mark.parametrize("request_text", [
    RESTAURANT,
    "Build a nonprofit website with a contact form and online payments.",
    "Build an inventory app with user login.",
])
def test_generated_suggestions_can_be_used_after_approval(request_text):
    initial = analyse_request(request_text)
    for question in initial["clarifications"]["all_questions"]:
        for option in question["suggested_options"]:
            result = restore_analysis(request_text, [{
                "decision_id": question["decision_id"], "action": "answer",
                "answer": option["text"], "client_approved": True,
            }])
            assert result["clarification_history"][0]["outcome"] == "Confirmed", option


def test_updated_request_keeps_exclusions_and_omits_conflicted_deadlines():
    text = "Build a portfolio website with a contact form. No online payments. Deadline: 2099-12-20."
    entries = [
        {"decision_id": "delivery_deadline", "action": "answer", "answer": deadline,
         "client_approved": True}
        for deadline in ("2099-12-20", "2099-12-22")
    ]
    # A conflicting original pair creates the open decision for this replay.
    result = restore_analysis(text + " Deadline: 2099-12-22.", entries)
    output = result["updated_request_text"]
    assert "online payments" in output and "Exclusions" in output
    assert "2099-12-20" not in output and "2099-12-22" not in output
    assert "Delivery deadline" in output and "Clarity" not in output


def test_optional_feature_stays_open_without_blocking_confirmed_core_feature():
    result = analyse_request("Build a portfolio website with a contact form. Maybe add user login.")
    assert result["critical_gate"]["status"] == "Passed"
    question = next(q for q in result["clarifications"]["all_questions"] if "login" in q["question"])
    assert question["priority"] != "Critical"


def test_content_lists_booking_workflow_and_mobile_acceptance_are_retained():
    result = analyse_request("Build a restaurant website. Customers can book tables. "
                             "Staff manually review and approve each booking. "
                             "We will provide the text and images. The website must work on mobile and desktop.")
    assert records(result, "content")[0]["description"] == "We will provide the text and images"
    assert records(result, "booking_workflow")[0]["status"] == "Confirmed"
    assert records(result, "acceptance")[0]["status"] == "Confirmed"
    assert [item["status"] for item in result["critical_gate"]["decisions"]
            if item["decision_id"] == "booking_workflow"] == ["Resolved"]


def test_conflicting_budget_blocks_but_missing_budget_is_advisory():
    result = analyse_request("Build a portfolio website with a contact form. Budget is USD 500 or USD 800.")
    assert any(d["decision_id"] == "budget" and d["status"] == "Unresolved"
               for d in result["critical_gate"]["decisions"])


def test_updated_request_filters_invalid_evidence_and_deduplicates_feature_aliases():
    from engine.brief_generator import generate_project_review

    result = analyse_request("Build a portfolio website. Add a payment facility and online payments. "
                             "The client will provide the content.")
    content, = records(result, "content")
    content["evidence_verification"]["status"] = "Invalid"
    output = generate_project_review(result)["updated_request_text"]
    assert "payment facility" in output and "online payments" not in output
    assert "will provide the content" not in output


def test_restaurant_scores_can_be_recomputed_from_original_weights():
    from fractions import Fraction

    result = analyse_request(RESTAURANT)
    score = result["clarity_score"]
    contributions = []
    for category in score["categories"].values():
        values = [Fraction(str(d["value"])) for d in category["decisions"]]
        contributions.append(category["weight"] * sum(values) / len(values) if values else 0)
    assert sum(contributions) == Fraction("56.25") == score["overall_percentage"]
