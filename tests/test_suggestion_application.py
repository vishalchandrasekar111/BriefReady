"""Regression coverage for the page and asset suggestion failures reproduced in Chrome."""

import pytest

from app import app


def analyse(client, text):
    response = client.post("/api/analyse", json={"request": text})
    assert response.status_code == 200
    return response.json


def question(result, decision):
    return next(q for q in result["clarifications"]["all_questions"] if q["decision_id"] == decision)


def accept(client, text, decision, answer):
    response = client.post("/api/clarify", json={"request": text, "history": [], "update": {
        "decision_id": decision, "action": "answer", "answer": answer, "client_approved": True,
    }})
    assert response.status_code == 200
    return response.json


def gate(result, decision):
    return next(d for d in result["critical_gate"]["decisions"] if d["decision_id"] == decision)


def test_approved_named_pages_resolve_a_confirmed_page_count_without_inflating_clarity():
    text = "Build a modern restaurant website with three pages and a contact form."
    with app.test_client() as client:
        initial = analyse(client, text)
        options = [o["text"] for o in question(initial, "page_scope")["suggested_options"]]
        assert "Home, Menu and Contact." in options
        assert "Home, Menu, About and Contact." not in options
        updated = accept(client, text, "page_scope", "Home, Menu and Contact.")
    assert gate(updated, "page_scope")["status"] == "Resolved"
    assert initial["clarity_score"]["overall_percentage"] == updated["clarity_score"]["overall_percentage"] == 53.75
    row, = [r for r in updated["requirements"] if r.get("requirement_kind") == "pages"]
    assert row["quotation"] == "Home, Menu and Contact."
    assert row["previous_evidence"][0]["quotation"] == "three pages"


def test_confirmed_scope_preserves_all_covered_tentative_mentions_and_resolves_them():
    text = "Build a restaurant website with online table booking. Maybe add a blog page. Possibly add a blog page."
    with app.test_client() as client:
        initial = analyse(client, text)
        options = question(initial, "page_scope")["suggested_options"]
        assert options and all("blog" in option["text"].casefold() for option in options)
        updated = accept(client, text, "page_scope", options[0]["text"])
    assert gate(updated, "page_scope")["status"] == "Resolved"
    contribution = lambda result: result["clarity_score"]["categories"]["Scope and deliverables"]["contribution"]
    assert (contribution(initial), contribution(updated)) == (12.5, 25)
    row, = [r for r in updated["requirements"] if r.get("requirement_kind") == "pages"]
    assert len(row["previous_evidence"]) == 2


@pytest.mark.parametrize("option_index", [0, 1])
def test_contextual_content_suggestion_assigns_both_stated_assets(option_index):
    text = "Build a nonprofit website with a contact form. Maybe we will supply text and images."
    with app.test_client() as client:
        initial = analyse(client, text)
        option = question(initial, "content_responsibility")["suggested_options"][option_index]["text"]
        assert "text" in option and "images" in option
        result = accept(client, text, "content_responsibility", option)
    row, = [r for r in result["requirements"] if r.get("requirement_kind") == "content"]
    assert row["status"] == "Confirmed"
    assert row["previous_evidence"][0]["quotation"] == "Maybe we will supply text and images"
    assert gate(result, "content_responsibility")["status"] == "Resolved"
    assert result["clarity_score"]["categories"]["Responsibilities"]["contribution"] == 5


def test_custom_page_list_conflicting_with_agreed_count_preserves_evidence():
    text = "Build a restaurant website with three pages and a contact form."
    with app.test_client() as client:
        result = accept(client, text, "page_scope", "Home, Menu, Reservations and Contact.")
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Conflict"
    assert len(event["evidence"]["quotation"].split(",")) == 3
    assert gate(result, "page_scope")["status"] == "Unresolved"
    assert any(r.get("quotation") == "three pages" and r.get("conflicting") for r in result["requirements"])


def test_vague_page_answer_explains_the_missing_information():
    text = "Build a nonprofit website with a contact form."
    with app.test_client() as client:
        result = accept(client, text, "page_scope", "not sure")
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert "name the launch pages" in event["reason"].casefold()


def test_provider_suggestions_respect_a_confirmed_vendor_exclusion():
    text = "Build a nonprofit website with a contact form and online payments. No Stripe."
    with app.test_client() as client:
        initial = analyse(client, text)
        options = question(initial, "payment_provider")["suggested_options"]
        assert [option["text"] for option in options] == ["Use any suitable payment provider."]
        result = accept(client, text, "payment_provider", options[0]["text"])
    assert result["clarification_history"][-1]["outcome"] == "Confirmed"
    assert gate(result, "payment_provider")["status"] == "Resolved"
    assert {row["description"] for row in result["requirements"] if row["polarity"] == "exclusion"} == {"Stripe"}
