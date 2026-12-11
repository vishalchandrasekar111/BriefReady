from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from engine.clarification_updates import (
    ClarificationError, MAX_ANSWER_LENGTH, MAX_CLARIFICATIONS, replay_clarifications, restore_analysis,
)
from engine.extractor import analyse_request

app = Flask(__name__)
MAX_REQUEST_LENGTH = 10_000
app.config.update(DEBUG=False, MAX_CONTENT_LENGTH=160 * 1024)


@app.get("/")
def index():
    return render_template(
        "index.html", max_request_length=MAX_REQUEST_LENGTH, max_answer_length=MAX_ANSWER_LENGTH,
        max_clarifications=MAX_CLARIFICATIONS,
    )


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.after_request
def set_response_headers(response):
    if response.mimetype == "text/html":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'"
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path in {"/api/analyse", "/api/clarify", "/api/restore", "/health"}:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    return jsonify(error="Request body is too large."), 413


class ApiInputError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@app.errorhandler(ApiInputError)
def invalid_api_input(error):
    return jsonify(error=str(error)), error.status


@app.errorhandler(ClarificationError)
def invalid_clarification(error):
    return jsonify(error=str(error)), 400


def _project_payload():
    if not request.is_json:
        raise ApiInputError("Send a JSON object containing a project request.", 415)
    try:
        payload = request.get_json(silent=True)
    except RecursionError:
        raise ApiInputError("The JSON request is nested too deeply.") from None
    if not isinstance(payload, dict):
        raise ApiInputError("Send a valid JSON object containing a project request.")
    text = payload.get("request")
    if not isinstance(text, str) or not text.strip():
        raise ApiInputError("Enter a project request before analysing.")
    if len(text) > MAX_REQUEST_LENGTH:
        raise ApiInputError(f"Keep the project request to {MAX_REQUEST_LENGTH:,} characters or fewer.", 413)
    return payload


@app.post("/api/analyse")
def analyse():
    payload = _project_payload()
    if set(payload) != {"request"}:
        raise ApiInputError("Send only the project request.")
    try:
        return jsonify(analyse_request(payload["request"]))
    except Exception:
        # Exception details may contain client data. Log only a fixed message.
        app.logger.error("Project request analysis failed.")
        return jsonify(error="The request could not be analysed. Please try again."), 500


@app.post("/api/clarify")
def clarify():
    request.max_content_length = 320 * 1024
    payload = _project_payload()
    if set(payload) != {"request", "history", "update"}:
        raise ApiInputError("Send only the original request, clarification history and next update.")
    try:
        return jsonify(replay_clarifications(payload["request"], payload["history"], payload["update"]))
    except ClarificationError:
        raise
    except Exception:
        app.logger.error("Project clarification failed.")
        return jsonify(error="The clarification could not be recorded. Please try again."), 500


@app.post("/api/restore")
def restore():
    request.max_content_length = 320 * 1024
    payload = _project_payload()
    if set(payload) != {"request", "history"}:
        raise ApiInputError("Send only the original request and clarification history.")
    try:
        return jsonify(restore_analysis(payload["request"], payload["history"]))
    except ClarificationError:
        raise
    except Exception:
        app.logger.error("Workspace restoration failed.")
        return jsonify(error="The workspace could not be restored. Please try again."), 500
