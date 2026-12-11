from app import app


def test_homepage_serves_heading_and_assets():
    with app.test_client() as client:
        homepage = client.get("/")
        assert homepage.status_code == 200
        assert "default-src 'self'" in homepage.headers["Content-Security-Policy"]
        assert "object-src 'none'" in homepage.headers["Content-Security-Policy"]
        assert homepage.headers["X-Content-Type-Options"] == "nosniff"
        html = homepage.get_data(as_text=True)
        assert '<h1 id="welcome-title">Before you build,<br>get the brief <em>right.</em></h1>' in html
        assert "Create project brief" in html
        for view in ("brief", "requirements", "clarifications", "insights"):
            assert f'data-view="{view}" aria-controls="{view}"' in html
        assert "<title>BriefReady — Team Akatsuki</title>" in html
        assert 'data-endpoint="/api/analyse"' in html
        assert '<details id="gate-details">' in html
        assert '<progress id="gate-progress"' in html

        for asset_url in ("/static/style.css", "/static/script.js"):
            assert asset_url in html
            asset = client.get(asset_url)
            assert asset.status_code == 200
            assert asset.data.strip()
        storage_module = client.get("/static/workspace_storage.mjs")
        assert storage_module.status_code == 200
        assert storage_module.mimetype in {"text/javascript", "application/javascript"}
