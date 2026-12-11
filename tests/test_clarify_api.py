import json
from datetime import date

import pytest

import app as server
from engine.clarification_updates import MAX_ANSWER_LENGTH, MAX_CLARIFICATIONS


RESTAURANT = (
    "Build a modern restaurant website with online table booking. "
    "My budget is ₹15,000. I need it ASAP."
)


@pytest.fixture
def client():
    with server.app.test_client() as client:
        yield client


def answer(decision_id="delivery_deadline", text="2026-12-20", approved=True):
    return {"action": "answer", "decision_id": decision_id, "answer": text, "client_approved": approved}


def clarify(client, update, history=(), text=RESTAURANT):
    response = client.post("/api/clarify", json={"request": text, "history": list(history), "update": update})
    assert response.status_code == 200, response.get_json()
    assert response.headers["Cache-Control"] == "no-store"
    return response.get_json()


def test_sequential_restaurant_clarifications_recalculate_every_view(client):
    steps = [
        ("delivery_deadline", "2026-12-20", 61.25, 3),
        ("page_scope", "Home page and menu page", 73.75, 4),
        ("content_responsibility", "The client will provide the content.", 78.75, 5),
        ("booking_workflow", "Staff review and approve each booking.", 78.75, 6),
    ]
    baseline = client.post("/api/analyse", json={"request": RESTAURANT}).get_json()
    assert baseline["clarity_progress"] == {
        "initial_percentage": 56.25, "current_percentage": 56.25, "difference_points": 0.0
    }
    entries = []
    for decision, text, score, count in steps:
        update = answer(decision, text)
        result = clarify(client, update, entries)
        recorded_entry = result["clarification_history"][-1]["entry"]
        assert recorded_entry["recorded_on"] == date.today().isoformat()
        assert {k: v for k, v in recorded_entry.items() if k != "recorded_on"} == update
        entries.append(recorded_entry)
        assert result["original_request"] == RESTAURANT
        assert result["clarity_progress"] == {
            "initial_percentage": 56.25, "current_percentage": score,
            "difference_points": score - 56.25,
        }
        assert result["clarity_score"]["overall_percentage"] == score
        assert result["critical_gate"]["resolved_count"] == count
        assert result["critical_gate"]["status"] == ("Passed" if count == 6 else "Not passed")
        assert result["clarification_history"][-1]["outcome"] == "Confirmed"
        assert [item["entry"] for item in result["clarification_history"]] == entries
        assert decision not in {item["decision_id"] for item in result["clarifications"]["all_questions"]}
        assert result == json.loads(json.dumps(result))
    assert len(result["requirements"]) == len(baseline["requirements"]) + 1
    assert len(result["sources"]) == 5
    assert "Staff review and approve each booking." in result["project_brief_text"]
    assert "2026-12-20" in result["project_brief_text"]
    assert {item["description"] for item in result["deliverables_checklist"]} == {
        "restaurant website", "online table booking", "Home page, menu page"
    }
    base_budget = next(row for row in baseline["requirements"] if row.get("decision_id") == "budget")
    assert base_budget in result["requirements"]
    assert len({row["id"] for row in result["requirements"]}) == len(result["requirements"])


def test_existing_requirement_retains_its_id_and_original_evidence(client):
    original = client.post("/api/analyse", json={"request": RESTAURANT}).get_json()
    before = next(row for row in original["requirements"] if row.get("decision_id") == "deadline")
    result = clarify(client, answer())
    row = next(row for row in result["requirements"] if row.get("decision_id") == "deadline")
    assert row["id"] == before["id"]
    assert row["status"] == "Confirmed"
    previous = row["previous_evidence"][0]
    assert previous["quotation"] == "ASAP"
    assert RESTAURANT[previous["start"]:previous["end"]] == "ASAP"
    assert previous["evidence_verification"] == before["evidence_verification"]
    assert row["client_confirmation"] == {
        "confirmed": True, "source_id": "client-answer-001", "answer": "2026-12-20"
    }
    assert "Recorded by the user" in row["reason"]


def test_valid_unicode_answer_and_original_whitespace_have_exact_offsets(client):
    original = f"  😀 {RESTAURANT}\r\n  "
    text = "  🗓️ Home page and menu page.  "
    result = clarify(client, answer("page_scope", text), text=original)
    assert result["original_request"] == original
    row = next(row for row in result["requirements"] if row.get("clarification_decision_id") == "page_scope")
    source = result["sources"][row["source_id"]]
    assert source == row["quotation"] == text
    assert source[row["start"]:row["end"]] == text
    evidence = row["evidence_verification"]
    assert evidence["status"] == "Verified"
    assert evidence["utf16_start"] == 0
    assert evidence["utf16_end"] == len(text) + 1
    encoded = source.encode("utf-16-le")
    assert encoded[evidence["utf16_start"] * 2:evidence["utf16_end"] * 2].decode("utf-16-le") == text


@pytest.mark.parametrize("text", ["ASAP", "Maybe December 20", "not sure", "Use Stripe", "2026-02-30"])
def test_unclear_deadline_is_retained_for_review_without_score_increase(client, text):
    result = clarify(client, answer(text=text))
    event = result["clarification_history"][-1]
    assert event["outcome"] == "Unclear"
    assert event["evidence"]["evidence_verification"]["status"] == "Verified"
    assert result["clarity_score"]["overall_percentage"] == 56.25
    assert result["critical_gate"]["resolved_count"] == 2
    assert next(row for row in result["requirements"] if row.get("decision_id") == "deadline")["status"] == "Unclear"


def test_irrelevant_booking_answer_and_ambiguous_workflow_do_not_resolve(client):
    for text in ("Staff approve invoices", "Staff approve each booking. Bookings are automatically confirmed."):
        result = clarify(client, answer("booking_workflow", text))
        assert result["clarification_history"][-1]["outcome"] == "Unclear"
        assert result["clarity_progress"]["current_percentage"] == 56.25
        assert result["critical_gate"]["resolved_count"] == 2


def test_approved_suggestion_can_be_applied_but_suggestion_alone_cannot(client):
    baseline = client.post("/api/analyse", json={"request": RESTAURANT}).get_json()
    booking = next(item for item in baseline["clarifications"]["all_questions"] if item["decision_id"] == "booking_workflow")
    option = booking["suggested_options"][0]
    assert baseline["clarification_history"] == []
    assert option["label"] == "Suggestion — not from client."
    body = {"request": RESTAURANT, "history": [], "update": answer("booking_workflow", option["text"], False)}
    assert client.post("/api/clarify", json=body).status_code == 400
    result = clarify(client, answer("booking_workflow", option["text"]))
    assert result["clarification_history"][-1]["outcome"] == "Confirmed"
    assert result["critical_gate"]["resolved_count"] == 3


def test_defer_preserves_scores_requirements_and_open_questions(client):
    baseline = client.post("/api/analyse", json={"request": RESTAURANT}).get_json()
    result = clarify(client, {"action": "defer", "decision_id": "page_scope"})
    for key in ("clarity_score", "critical_gate", "requirements", "sources", "clarifications"):
        assert result[key] == baseline[key]
    assert result["clarification_history"][-1]["outcome"] == "Deferred"
    assert result["clarification_history"][-1]["evidence"] is None


def test_contradictory_follow_up_reopens_gate_and_retains_both_answers(client):
    first = answer()
    accepted = clarify(client, first)
    result = clarify(client, answer(text="2026-12-22"), [first])
    assert result["clarification_history"][-1]["outcome"] == "Conflict"
    assert result["sources"]["client-answer-001"] == "2026-12-20"
    assert result["sources"]["client-answer-002"] == "2026-12-22"
    row = next(row for row in result["requirements"] if row.get("decision_id") == "deadline")
    assert row["status"] == "Unclear"
    assert row["conflicting"]
    assert row["quotation"] == "2026-12-20"
    assert row["previous_evidence"][0]["quotation"] == "ASAP"
    assert "2026-12-20" not in result["project_brief_text"]
    assert result["clarity_progress"]["current_percentage"] < accepted["clarity_progress"]["current_percentage"]
    decision = next(item for item in result["critical_gate"]["decisions"] if item["decision_id"] == "delivery_deadline")
    assert "contradiction" in decision["reason"]


def test_same_answer_twice_does_not_create_a_duplicate(client):
    update = answer()
    first = clarify(client, update)
    second = clarify(client, update, [update])
    assert len(first["requirements"]) == len(second["requirements"])
    assert first["clarity_score"] == second["clarity_score"]
    assert len(second["clarification_history"]) == 2


def test_added_page_does_not_silently_resolve_a_different_unclear_page(client):
    request = "Build a restaurant website. Maybe add a menu page."
    result = clarify(client, answer("page_scope", "Home page"), text=request)
    pages = {row["description"]: row["status"] for row in result["requirements"]
             if row.get("requirement_kind") == "pages"}
    assert pages == {"menu page": "Unclear", "Home page": "Confirmed"}
    assert next(item for item in result["critical_gate"]["decisions"]
                if item["decision_id"] == "page_scope")["status"] == "Unresolved"


def test_an_existing_deadline_contradiction_does_not_get_confirmation_credit(client):
    request = "Build a restaurant website. Deliver by 2026-12-20. Deliver by 2026-12-22."
    result = clarify(client, answer(), text=request)
    assert result["clarification_history"][-1]["outcome"] == "Conflict"
    assert result["clarity_score"]["categories"]["Deadline"]["clarity"] == 0.5


def test_confirmed_exclusion_never_becomes_a_deliverable(client):
    request = "Build a restaurant website with a homepage and contact form. Maybe add online payments."
    result = clarify(client, answer("main_functionality", "No online payments."), text=request)
    row = next(row for row in result["requirements"] if row.get("decision_id") == "feature:online payment")
    assert (row["status"], row["polarity"]) == ("Confirmed", "exclusion")
    assert row["description"] not in [item["description"] for item in result["deliverables_checklist"]]
    assert row["description"] in [item["description"] for item in result["project_brief"]["confirmed_exclusions"]]


@pytest.mark.parametrize("update", [
    answer(approved=False),
    answer(approved="true"),
    {key: value for key, value in answer().items() if key != "client_approved"},
    answer(text=" "),
    answer(text=123),
    answer(text="x" * (MAX_ANSWER_LENGTH + 1)),
    answer(decision_id="made-up"),
    answer(decision_id=["deadline"]),
    answer(decision_id="budget"),  # Already confirmed in the original.
    {**answer(), "status": "Confirmed"},
    {"action": "defer", "decision_id": "page_scope", "answer": "Home page"},
])
def test_invalid_updates_are_rejected(client, update):
    response = client.post("/api/clarify", json={"request": RESTAURANT, "history": [], "update": update})
    assert response.status_code == 400
    assert response.headers["Cache-Control"] == "no-store"
    assert response.get_json()["error"]


@pytest.mark.parametrize("extra, history", [
    ({"clarity_score": 100}, []),
    ({"critical_gate": {"status": "Passed"}}, []),
    ({}, "not a history"),
    ({}, [{**answer(), "evidence_verification": {"status": "Verified"}}]),
    ({}, [answer(approved=False)]),
    ({}, [answer()] * MAX_CLARIFICATIONS),
])
def test_manipulated_inputs_cannot_supply_derived_state_or_bypass_replay(client, extra, history):
    response = client.post("/api/clarify", json={
        "request": RESTAURANT, "history": history, "update": answer("page_scope", "Home page"), **extra
    })
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_malformed_json_and_unexpected_failure_do_not_expose_answers(client, monkeypatch, caplog):
    assert client.post("/api/clarify", data="{", content_type="application/json").status_code == 400

    def fail(*args):
        raise RuntimeError("private client answer")

    monkeypatch.setattr(server, "replay_clarifications", fail)
    response = client.post("/api/clarify", json={"request": RESTAURANT, "history": [], "update": answer()})
    assert response.status_code == 500
    assert "private client answer" not in response.get_data(as_text=True)
    assert "private client answer" not in caplog.text


def test_follow_up_exclusion_detects_conflict_with_originally_confirmed_feature(client):
    request = "Build a restaurant website with online payments. Maybe add user login."
    first = answer("main_functionality", "Add user login.")
    accepted = clarify(client, first, text=request)
    assert accepted["clarification_history"][-1]["outcome"] == "Confirmed"

    contradiction = clarify(client, answer("main_functionality", "No online payments."), [first], text=request)
    assert contradiction["clarification_history"][-1]["outcome"] == "Conflict"
    payments = next(row for row in contradiction["requirements"] if row.get("decision_id") == "feature:online payment")
    assert payments["status"] == "Unclear"
    assert payments["conflicting"]
    assert len([row for row in contradiction["requirements"] if row.get("decision_id") == "feature:online payment"]) == 1


def test_clarifying_project_type_adds_profile_specific_missing_decisions(client):
    request = "Automate our customer workflow."
    result = clarify(client, answer("project_type", "Build a restaurant website."), text=request)
    assert result["critical_gate"]["project_type"] == "website"
    missing = {row.get("decision_id") for row in result["requirements"] if row["status"] == "Missing"}
    assert {"pages", "content", "hosting", "features", "deadline", "budget", "acceptance"} <= missing
    assert "hosting" in {q["decision_id"] for q in result["clarifications"]["all_questions"]}
