from app import app


def test_homepage_serves_heading_and_assets():
    with app.test_client() as client:
        homepage = client.get("/")
        assert homepage.status_code == 200
        html = homepage.get_data(as_text=True)
        assert "<h1>Project brief workspace</h1>" in html
        assert "<title>BriefReady — Team Akatsuki</title>" in html
        assert 'data-endpoint="/api/analyse"' in html
        assert '<details id="gate-details">' in html
        assert '<progress id="gate-progress"' in html

        for asset_url in ("/static/style.css", "/static/script.js"):
            assert asset_url in html
            asset = client.get(asset_url)
            assert asset.status_code == 200
            assert asset.data.strip()
