"""Роздача фронтенду: файли поза текою збірки недоступні, маршрути застосунку відкриваються."""
import pytest

from app import main


@pytest.fixture
def dist(tmp_path, monkeypatch):
    root = tmp_path / "frontend" / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (root / "assets" / "a.js").write_text("ok", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=1", encoding="utf-8")
    monkeypatch.setattr(main, "DIST", root)
    return root


@pytest.mark.parametrize("path", ["/..%2f..%2f.env", "/%2e%2e/%2e%2e/.env", "/..%5c..%5c.env", "/assets/..%2f..%2f..%2f.env"])
def test_no_path_traversal(client, dist, path):
    assert "SECRET" not in client.get(path).text


def test_absolute_path_is_rejected(dist):
    assert main.safe_static(dist, str(dist.parent.parent / ".env")) is None


def test_spa_routes_and_assets(client, dist):
    page = client.get("/projects/1/signals")
    assert page.status_code == 200 and "app" in page.text and page.headers["cache-control"] == "no-cache"
    assert client.get("/assets/a.js").text == "ok"
    assert client.get("/assets/old-chunk.js").status_code == 404
    assert client.get("/api/nothing").status_code == 404
