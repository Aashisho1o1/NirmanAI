import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(fresh_db, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>NirmanAI shell</html>")
    (dist / "assets" / "app.js").write_text("console.log('app')")
    monkeypatch.setenv("FRONTEND_DIST", str(dist))
    import backend.main
    with TestClient(importlib.reload(backend.main).app) as c:
        yield c


def test_root_and_client_routes_serve_the_spa(client):
    assert "NirmanAI shell" in client.get("/").text
    assert "NirmanAI shell" in client.get("/discover").text


def test_static_assets_are_served(client):
    assert client.get("/assets/app.js").text == "console.log('app')"


def test_unknown_api_paths_stay_json_404(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404 and resp.headers["content-type"].startswith("application/json")


def test_api_routes_win_over_the_spa(client):
    assert client.get("/api/health").json()["status"] == "ok"
