from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from engine.extractor import analyse_request

app = Flask(__name__)
MAX_REQUEST_LENGTH = 10_000
app.config["MAX_CONTENT_LENGTH"] = 160 * 1024


@app.get("/")
def index():
    return render_template("index.html", max_request_length=MAX_REQUEST_LENGTH)


@app.after_request
def disable_analysis_caching(response):
    if request.path == "/api/analyse":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    return jsonify(error="Request body is too large."), 413


@app.post("/api/analyse")
def analyse():
    if not request.is_json:
        return jsonify(error="Send a JSON object containing a project request."), 415
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Send a valid JSON object containing a project request."), 400
    text = payload.get("request")
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="Enter a project request before analysing."), 400
    if len(text) > MAX_REQUEST_LENGTH:
        return jsonify(error=f"Keep the project request to {MAX_REQUEST_LENGTH:,} characters or fewer."), 413

    try:
        return jsonify(analyse_request(text))
    except Exception:
        # Exception details may contain client data. Log only a fixed message.
        app.logger.error("Project request analysis failed.")
        return jsonify(error="The request could not be analysed. Please try again."), 500
