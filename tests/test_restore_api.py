import pytest

import app as server


RESTAURANT = (
    "Build a modern restaurant website with online table booking. "
    "My budget is ₹15,000. I need it ASAP."
)


def answer(decision_id, text):
    return {"action": "answer", "decision_id": decision_id, "answer": text, "client_approved": True}


ENTRIES = [
    answer("delivery_deadline", "2026-12-20"),
    answer("page_scope", "🗓️ Home page and menu page."),
    answer("content_responsibility", "The client will provide the content."),
    answer("booking_workflow", "Staff review and approve each booking."),
]


@pytest.fixture
def client():
    with server.app.test_client() as client:
        yield client


def restore(client, entries, text=RESTAURANT):
    response = client.post("/api/restore", json={"request": text, "history": entries})
    assert response.status_code == 200, response.get_json()
    assert response.headers["Cache-Control"] == "no-store"
    return response.get_json()


def test_history_uses_backend_scores_and_keeps_clarity_and_gate_independent(client):
    conflict = answer("delivery_deadline", "2026-12-22")
    result = restore(client, [*ENTRIES, conflict])
    points = result["clarity_timeline"]
    assert [point["clarity_percentage"] for point in points] == [56.25, 61.25, 73.75, 78.75, 78.75, 73.75]
    assert [point["label"] for point in points] == [
        "Initial analysis", "Delivery deadline", "Page scope", "Content responsibility",
        "Booking workflow", "Delivery deadline",
    ]
    assert [point["resolved_count"] for point in points] == [2, 3, 4, 5, 6, 5]
    assert [point["total_applicable"] for point in points] == [4, 4, 5, 6, 6, 6]
    assert points[-2]["gate_status"] == "Passed"
    assert points[-1]["gate_status"] == "Not passed"
    assert points[-1]["outcome"] == "Conflict"
    assert result["clarity_progress"] == {
        "initial_percentage": 56.25, "current_percentage": 73.75, "difference_points": 17.5,
    }
    assert [point["entry_id"] for point in points[1:]] == [
        record["id"] for record in result["clarification_history"]
    ]


def test_restore_is_identical_to_live_analysis_and_does_not_duplicate_history(client):
    text = f"  {RESTAURANT}\r\n  "
    initial = client.post("/api/analyse", json={"request": text}).get_json()
    assert restore(client, [], text) == initial
    assert len(initial["clarity_timeline"]) == 1
    assert initial["clarity_timeline"][0]["entry_id"] is None
    live = client.post("/api/clarify", json={"request": text, "history": ENTRIES[:-1], "update": ENTRIES[-1]})
    assert live.status_code == 200
    live_json = live.get_json()
    live_entries = [item["entry"] for item in live_json["clarification_history"]]
    restored = restore(client, live_entries, text)
    assert restored == live_json == restore(client, live_entries, text)
    assert restore(client, ENTRIES, text)["clarity_score"] == live_json["clarity_score"]
    assert restored["original_request"] == text
    assert len(restored["clarification_history"]) == len(ENTRIES)
    row = next(row for row in restored["requirements"] if row.get("clarification_decision_id") == "page_scope")
    source = restored["sources"][row["source_id"]]
    evidence = row["evidence_verification"]
    assert source[row["start"]:row["end"]] == ENTRIES[1]["answer"]
    assert evidence["status"] == "Verified"
    assert evidence["utf16_end"] == len(source) + 1


def test_deferred_and_vague_entries_still_get_a_timeline_point(client):
    defer = {"action": "defer", "decision_id": "page_scope"}
    vague = answer("delivery_deadline", "ASAP")
    points = restore(client, [defer, vague])["clarity_timeline"]
    assert [point["clarity_percentage"] for point in points] == [56.25, 56.25, 56.25]
    assert [point["outcome"] for point in points] == ["Initial", "Deferred", "Unclear"]


@pytest.mark.parametrize("payload", [
    {"history": []},
    {"request": RESTAURANT},
    {"request": RESTAURANT, "history": "corrupt"},
    {"request": RESTAURANT, "history": [{**ENTRIES[0], "client_approved": False}]},
    {"request": RESTAURANT, "history": [{**ENTRIES[0], "status": "Confirmed"}]},
    {"request": RESTAURANT, "history": [answer("invented-decision", "2026-12-20")]},
    {"request": RESTAURANT, "history": [answer("delivery_deadline", "a" * (server.MAX_ANSWER_LENGTH + 1))]},
    {"request": RESTAURANT, "history": [ENTRIES[0]] * (server.MAX_CLARIFICATIONS + 1)},
    {"request": RESTAURANT, "history": [], "clarity_score": 100},
    {"request": RESTAURANT, "history": [], "critical_gate": {"status": "Passed"}},
])
def test_restore_rejects_invalid_history_and_derived_inputs(client, payload):
    response = client.post("/api/restore", json=payload)
    assert response.status_code == 400
    assert response.headers["Cache-Control"] == "no-store"
    assert response.get_json()["error"]


def test_full_history_can_be_restored_at_the_existing_entry_limit(client):
    defer = {"action": "defer", "decision_id": "page_scope"}
    result = restore(client, [defer] * server.MAX_CLARIFICATIONS)
    assert len(result["clarification_history"]) == server.MAX_CLARIFICATIONS
    assert len(result["clarity_timeline"]) == server.MAX_CLARIFICATIONS + 1
    assert result["clarity_progress"]["current_percentage"] == 56.25


def test_restore_retains_existing_request_length_limit(client):
    response = client.post("/api/restore", json={"request": "x" * (server.MAX_REQUEST_LENGTH + 1), "history": []})
    assert response.status_code == 413
    assert response.headers["Cache-Control"] == "no-store"


def test_restore_does_not_expose_internal_failure(client, monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("private request and answer")

    monkeypatch.setattr(server, "restore_analysis", fail)
    response = client.post("/api/restore", json={"request": RESTAURANT, "history": []})
    assert response.status_code == 500
    assert response.headers["Cache-Control"] == "no-store"
    assert "private request and answer" not in response.get_data(as_text=True)
    assert "private request and answer" not in caplog.text
