import json

from engine.brief_generator import generate_project_review
from engine.clarity_score import calculate_clarity_score
from engine.critical_gate import evaluate_critical_gate
from engine.evidence import verify_requirement
from engine.extractor import analyse_request


RESTAURANT = (
    "Build a modern restaurant website with online table booking. "
    "My budget is ₹15,000. I need it ASAP."
)


def test_restaurant_review_uses_confirmed_facts_and_preserves_source_references():
    result = analyse_request(RESTAURANT)
    brief = result["project_brief"]
    assert brief["original_request"] == RESTAURANT
    assert brief["clarity_percentage"] == result["clarity_score"]["overall_percentage"] == 56.25
    assert brief["critical_gate_status"] == result["critical_gate"]["status"] == "Not passed"
    assert result["critical_gate"]["resolved_count"] == 2
    assert result["critical_gate"]["total_applicable"] == 4
    website_item, booking_item = result["deliverables_checklist"]
    assert website_item["description"] == "restaurant website"
    assert website_item["requirement_ids"] == ["req-002"]
    assert booking_item["description"] == "online table booking"
    assert booking_item["id"] == "deliverable-5f9e5fffc7068319"
    assert booking_item["requirement_ids"] == ["req-003"]
    assert len(brief["categories"]) == 7
    confirmed = [
        item for section in brief["categories"].values() for item in section["confirmed_requirements"]
    ]
    assert [item["description"] for item in confirmed] == ["restaurant website", "online table booking", "₹15,000"]
    for item in confirmed:
        evidence = item["evidence"]
        assert evidence["requirement_id"] == item["requirement_id"]
        assert evidence["source_id"] == result["source_id"]
        assert RESTAURANT[evidence["start"]:evidence["end"]] == evidence["quotation"]
    booking = brief["categories"]["Functional requirements"]["to_be_confirmed"]
    assert [(item["decision_id"], item["status"]) for item in booking] == [
        ("booking_workflow", "To be confirmed")
    ]
    assert booking[0]["requirement_ids"] == [confirmed[1]["requirement_id"]]
    assert result["project_brief_text"].endswith(RESTAURANT)
    assert "Confirm Booking workflow" in result["project_brief_text"]
    assert json.loads(json.dumps(result)) == result


def test_checklist_filters_and_deduplicates_actual_deliverables():
    text = (
        "Build a restaurant website with a homepage, three pages, and a responsive design. "
        "Add a contact form. Add a contact form. Maybe add user login. "
        "Do not add online payments. Include source code. "
        "Budget: USD 400. Deliver in two weeks."
    )
    result = analyse_request(text)
    checklist = result["deliverables_checklist"]
    assert [item["description"] for item in checklist] == [
        "restaurant website", "homepage", "contact form", "source code"
    ]
    assert all(item["checked"] is False for item in checklist)
    contact_id = checklist[2]["id"]
    assert len(checklist[2]["requirement_ids"]) == 2
    reordered = analyse_request("Add a contact form. " + text)["deliverables_checklist"]
    assert next(item["id"] for item in reordered if item["description"] == "contact form") == contact_id
    assert [item["description"] for item in result["project_brief"]["confirmed_exclusions"]] == [
        "online payments"
    ]
    assert "Confirmed exclusions\n- online payments" in result["project_brief_text"]


def test_invalid_evidence_is_open_and_excluded_from_confirmed_lists():
    analysis = analyse_request(RESTAURANT)
    rows = analysis["requirements"]
    booking = next(row for row in rows if row.get("rule_id") == "booking")
    invalid = verify_requirement({**booking, "quotation": "fiction"}, {analysis["source_id"]: RESTAURANT})
    rows = [invalid if row is booking else row for row in rows]
    review = generate_project_review({
        **analysis,
        "requirements": rows,
        "clarity_score": calculate_clarity_score(rows),
        "critical_gate": evaluate_critical_gate(rows),
    })
    assert [item["description"] for item in review["deliverables_checklist"]] == ["restaurant website"]
    assert review["project_brief"]["categories"]["Functional requirements"]["confirmed_requirements"] == []
    questions = review["clarifications"]["all_questions"]
    assert any(booking["id"] in item["requirement_ids"] and "invalid" in item["reason"] for item in questions)


def test_conflicting_requirements_do_not_appear_as_confirmed():
    result = analyse_request(
        "Build a restaurant website. Add a contact form. Add online payments. "
        "Do not add online payments. Budget: USD 300. Budget: USD 400. "
        "The client will provide the content. You will provide the content."
    )
    assert [item["description"] for item in result["deliverables_checklist"]] == [
        "restaurant website", "contact form"
    ]
    assert result["project_brief"]["confirmed_exclusions"] == []
    for category in ("Budget", "Responsibilities"):
        assert result["project_brief"]["categories"][category]["confirmed_requirements"] == []
    by_decision = {item["decision_id"]: item for item in result["clarifications"]["all_questions"]}
    assert "conflict" in by_decision["budget"]["reason"]
    assert "contradiction" in by_decision["content_responsibility"]["reason"]
    assert "online payments" in by_decision["main_functionality"]["question"]


def test_questions_are_prioritised_deduplicated_and_keep_all_open_items():
    result = analyse_request(RESTAURANT)
    clarifications = result["clarifications"]
    questions = clarifications["all_questions"]
    assert clarifications["prioritised_questions"] == questions[:2]
    assert all(q["optional"] for q in questions[2:])
    assert [item["priority"] for item in questions] == ["Critical"] * 2 + ["High"] * 2 + ["Normal"] * 3
    assert [item["decision_id"] for item in questions[:4]] == [
        "delivery_deadline", "booking_workflow", "design:modern", "page_scope"
    ]
    assert len({item["id"] for item in questions}) == len(questions)
    assert len({item["decision_id"] for item in questions}) == len(questions)
    assert questions[3]["requirement_ids"] == [
        next(row["id"] for row in result["requirements"] if row.get("decision_id") == "pages")
    ]
    assert questions == analyse_request(RESTAURANT)["clarifications"]["all_questions"]


def test_options_have_provenance_labels_and_are_separate_from_confirmed_output():
    result = analyse_request(RESTAURANT)
    clarifications = result["clarifications"]
    options = [option for item in clarifications["all_questions"] for option in item["suggested_options"]]
    assert options
    assert {option["label"] for option in options} == {"Suggestion — not from client."}
    for item in clarifications["all_questions"]:
        assert item["allow_custom_answer"]
        assert item["defer_option"] == "To be confirmed"
    for option in options:
        assert option["text"] not in result["project_brief_text"]
        option["text"] = "An unconfirmed replacement suggestion."
    assert result["clarity_score"] == calculate_clarity_score(result["requirements"])
    page = next(q for q in clarifications["all_questions"] if q["decision_id"] == "page_scope")
    assert page["optional"] and "Which pages should be included" in page["question"]
    assert page["question"] not in clarifications["prioritised_questions_text"]
    assert "Suggestion — not from client." in clarifications["prioritised_questions_text"]


def test_manual_review_questions_retain_source_offsets_without_guessing_intent():
    text = "Build a restaurant website. Encode recipe cards into QR art."
    result = analyse_request(text)
    [question] = [item for item in result["clarifications"]["all_questions"] if "source_reference" in item]
    reference = question["source_reference"]
    assert text[reference["start"]:reference["end"]] == reference["quotation"]
    assert "Encode recipe cards into QR art" in question["question"]
    assert question["priority"] == "Normal"
    assert question["suggested_options"] == []


def test_verified_software_product_is_deduplicated_and_business_goal_stays_in_brief():
    text = ("Build an inventory app. Deliver an inventory app. "
            "Reduce manual data entry. Maybe build a business website.")
    analysis = analyse_request(text)
    goal = "Reduce manual data entry"
    start = text.index(goal)
    goal_record = verify_requirement({
        "id": "goal-001",
        "category": "Project objective",
        "requirement_kind": "objective",
        "description": goal,
        "status": "Confirmed",
        "polarity": "inclusion",
        "source_id": analysis["source_id"],
        "quotation": goal,
        "start": start,
        "end": start + len(goal),
    }, {analysis["source_id"]: text})
    rows = [*analysis["requirements"], goal_record]
    review = generate_project_review({
        **analysis,
        "requirements": rows,
        "clarity_score": calculate_clarity_score(rows),
        "critical_gate": evaluate_critical_gate(rows),
    })
    [product] = review["deliverables_checklist"]
    assert product["description"] == "inventory app"
    assert product["requirement_ids"] == ["req-001", "req-002"]
    objectives = review["project_brief"]["categories"]["Project objective"]["confirmed_requirements"]
    assert any(item["requirement_id"] == "goal-001" for item in objectives)
    assert analyse_request("Build an inventory app.")["deliverables_checklist"][0]["id"] == product["id"]
