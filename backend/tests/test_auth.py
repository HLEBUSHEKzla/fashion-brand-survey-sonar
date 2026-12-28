from tests.conftest import PASSWORD


def test_wrong_password(client, project):
    r = client.post("/api/auth/login", data={"username": project["users"]["analyst"], "password": PASSWORD + "x"})
    assert r.status_code == 401


def test_no_token(client, project):
    assert client.get("/api/projects").status_code == 401
    assert client.get(f"/api/projects/{project['id']}/signals").status_code == 401


def test_broken_token(client, project):
    r = client.get("/api/projects", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


def test_refresh_token_is_not_access_token(client, project):
    r = client.post("/api/auth/login", data={"username": project["users"]["viewer"], "password": PASSWORD}).json()
    assert "refresh_token" in r, r
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {r['refresh_token']}"}).status_code == 401
    new = client.post("/api/auth/refresh", json={"refresh_token": r["refresh_token"]})
    assert new.status_code == 200 and new.json()["access_token"]


def test_project_isolation(client, project, outsider):
    """Користувач чужого проєкту не бачить даних цього."""
    assert client.get(f"/api/projects/{project['id']}/fragments", headers=outsider).status_code == 403
    assert client.post(f"/api/projects/{project['id']}/chat", headers=outsider, json={"question": "що там?"}).status_code == 403


def test_viewer_cannot_change(client, project, viewer):
    pid = project["id"]
    assert client.get(f"/api/projects/{pid}", headers=viewer).status_code == 200
    assert client.post(f"/api/projects/{pid}/demo", headers=viewer).status_code == 403
    assert client.post(f"/api/projects/{pid}/pipeline/run", headers=viewer).status_code == 403
    assert client.post(f"/api/projects/{pid}/decisions", headers=viewer,
                       json={"gate": "data", "choice": "approve", "reason": "спроба глядача"}).status_code == 403
