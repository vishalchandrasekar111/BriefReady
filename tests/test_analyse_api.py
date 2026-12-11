import pytest

import app as server


RESTAURANT = (
    "Build a modern restaurant website with online table booking. "
    "My budget is ₹15,000. I need it ASAP."
)


@pytest.fixture
def client():
    with server.app.test_client() as client:
        yield client


def test_restaurant_endpoint_returns_complete_engine_result(client):
    response = client.post("/api/analyse", json={"request": RESTAURANT})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    result = response.get_json()
    assert result == server.analyse_request(RESTAURANT)
    assert {
        "original_request", "source_id", "requirements", "manual_review", "clarity_score",
        "critical_gate", "project_brief", "project_brief_text", "updated_request_text", "deliverables_checklist",
        "clarifications",
    } <= result.keys()
    assert result["clarity_score"]["overall_percentage"] == 56.25
    gate = result["critical_gate"]
    assert (gate["status"], gate["resolved_count"], gate["total_applicable"]) == ("Not passed", 2, 4)
    assert [sum(row["status"] == status for row in result["requirements"])
            for status in ("Confirmed", "Unclear", "Missing")] == [3, 2, 4]
    assert [item["description"] for item in result["deliverables_checklist"]] == [
        "restaurant website", "online table booking"
    ]


def test_api_preserves_original_unicode_and_markup(client):
    text = "  😀 Budget: ₹15,000.\r\n<script>alert('hello')</script>  "
    result = client.post("/api/analyse", json={"request": text}).get_json()
    assert result["original_request"] == text
    budget = next(row for row in result["requirements"] if row["category"] == "Budget")
    assert budget["quotation"] == "₹15,000"
    assert budget["evidence_verification"]["utf16_start"] == budget["start"] + 1


@pytest.mark.parametrize("payload", [{}, {"request": ""}, {"request": "\r\n \t"}, {"request": None},
                                     {"request": 10}, {"request": ["text"]}, {"request": {}}, ["text"]])
def test_missing_empty_and_incorrect_input_types(client, payload):
    response = client.post("/api/analyse", json=payload)
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_invalid_json(client):
    response = client.post("/api/analyse", data='{"request":', content_type="application/json")
    assert response.status_code == 400
    assert response.get_json()["error"]


@pytest.mark.parametrize("endpoint", ["/api/analyse", "/api/clarify", "/api/restore"])
def test_excessive_json_nesting_returns_safe_client_error(client, endpoint, caplog):
    data = '{"request":' + "[" * 1200 + "0" + "]" * 1200 + "}"
    response = client.post(endpoint, data=data, content_type="application/json")
    assert response.status_code == 400
    # Python versions differ in how deeply their JSON decoders can parse.
    assert response.get_json()["error"] in {
        "The JSON request is nested too deeply.",
        "Enter a project request before analysing.",
    }
    assert response.headers["Cache-Control"] == "no-store"
    assert "Traceback" not in caplog.text


def test_invalid_content_type(client):
    response = client.post("/api/analyse", data=RESTAURANT, content_type="text/plain")
    assert response.status_code == 415
    assert response.get_json()["error"]


def test_valid_json_with_overlength_request(client):
    response = client.post("/api/analyse", json={"request": "😀" * (server.MAX_REQUEST_LENGTH + 1)})
    assert response.status_code == 413
    assert "characters" in response.get_json()["error"]


def test_oversized_body_returns_json(client):
    response = client.post(
        "/api/analyse",
        data=b"x" * (server.app.config["MAX_CONTENT_LENGTH"] + 1),
        content_type="application/json",
    )
    assert response.status_code == 413
    assert response.get_json() == {"error": "Request body is too large."}


def test_internal_errors_do_not_expose_or_log_request_details(client, monkeypatch, caplog):
    def fail(text):
        raise RuntimeError(text)

    monkeypatch.setattr(server, "analyse_request", fail)
    response = client.post("/api/analyse", json={"request": "private text for this test"})
    assert response.status_code == 500
    assert response.get_json() == {"error": "The request could not be analysed. Please try again."}
    assert "private text" not in caplog.text
    assert "Traceback" not in caplog.text


def test_analyse_rejects_unexpected_keys_and_non_standard_nan_payloads(client):
    extra = client.post("/api/analyse", json={"request": RESTAURANT, "clarity_score": 100})
    assert extra.status_code == 400
    assert extra.get_json()["error"]

    nan_payload = client.post("/api/analyse", data='{"request": "Build a website.", "x": NaN}', content_type="application/json")
    assert nan_payload.status_code == 400
    assert nan_payload.get_json()["error"]


def test_script_js_avoids_raw_html_injection_sinks():
    from pathlib import Path
    source = (Path(server.__file__).resolve().parent / "static" / "script.js").read_text(encoding="utf-8")
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in source
