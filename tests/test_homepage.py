from app import app


def test_homepage_serves_heading_and_assets():
    with app.test_client() as client:
        homepage = client.get("/")
        assert homepage.status_code == 200
        html = homepage.get_data(as_text=True)
        assert "<h1>BriefReady — Team Akatsuki</h1>" in html

        for asset_url in ("/static/style.css", "/static/script.js"):
            assert asset_url in html
            asset = client.get(asset_url)
            assert asset.status_code == 200
            assert asset.data.strip()
