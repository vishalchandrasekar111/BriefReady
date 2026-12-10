import os
import subprocess
import sys
from pathlib import Path
from pkgutil import resolve_name

import pytest
from werkzeug.test import Client

import app as server


def test_health_is_lightweight_and_uncacheable(monkeypatch):
    def unexpected_processing(*args, **kwargs):
        pytest.fail("Health checks must not read client data or invoke the analysis engine.")

    monkeypatch.setattr(server, "analyse_request", unexpected_processing)
    monkeypatch.setattr(server, "replay_clarifications", unexpected_processing)
    monkeypatch.setattr(server, "restore_analysis", unexpected_processing)
    monkeypatch.setattr(server, "_project_payload", unexpected_processing)
    with server.app.test_client() as client:
        response = client.get("/health", data="synthetic ignored body")
        assert response.status_code == 200
        assert response.get_json() == {"status": "ok"}
        assert response.headers["Cache-Control"] == "no-store"
        assert client.head("/health").data == b""


def test_wsgi_entry_point_serves_assets_and_rules_outside_the_project_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    application = resolve_name("app:app")
    assert application is server.app
    client = Client(application)
    assert client.get("/").status_code == 200
    module = client.get("/static/workspace_storage.mjs")
    assert module.status_code == 200
    assert module.mimetype in {"application/javascript", "text/javascript"}
    assert module.headers["X-Content-Type-Options"] == "nosniff"
    response = client.post("/api/analyse", json={"request": "Build a restaurant website."})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.get_json()["critical_gate"]["project_type"] == "website"


def test_wsgi_import_forces_debug_off():
    completed = subprocess.run(
        [sys.executable, "-c", "from app import app; assert not app.debug"],
        cwd=Path(server.__file__).parent,
        env={**os.environ, "FLASK_DEBUG": "1"},
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr


@pytest.mark.skipif(os.name != "posix", reason="Gunicorn runs on POSIX platforms.")
def test_gunicorn_can_import_wsgi_entry_point():
    from gunicorn.util import import_app

    assert import_app("app:app") is server.app
