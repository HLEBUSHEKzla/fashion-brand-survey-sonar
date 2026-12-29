"""Керування проєктом: учасники, пароль, видалення, експорт, рішення, ліміти запитів."""
import secrets

import pytest

from app.modules.identity.api import Role, create_user, grant
from app.modules.projects.api import create_project
from app.shared.db import SessionLocal
from tests.conftest import PASSWORD, login


@pytest.fixture()
def own(client):
    """Окремий проєкт на кожен тест, щоб видалення не чіпало інших."""
    tag = secrets.token_hex(4)
    with SessionLocal() as s:
        p = create_project(s, f"Проєкт {tag}")
        u = create_user(s, f"{tag}@test.local", "Власниця", PASSWORD)
        grant(s, u.id, p.id, Role.OWNER)
    return {"id": p.id, "name": p.name, "user_id": u.id, "email": u.email, "h": login(client, u.email), "url": f"/api/projects/{p.id}"}


def test_members_lifecycle(client, own):
    email = f"{secrets.token_hex(4)}@test.local"
    url = own["url"] + "/members"
    assert client.post(url, headers=own["h"], json={"email": email, "role": "viewer"}).status_code == 422  # новому потрібен пароль
    r = client.post(url, headers=own["h"], json={"email": email, "role": "viewer", "password": PASSWORD})
    uid = next(m["user_id"] for m in r.json() if m["email"] == email)
    guest = login(client, email)
    assert client.get(own["url"], headers=guest).status_code == 200
    assert client.patch(f"{url}/{uid}", headers=guest, json={"role": "owner"}).status_code == 403  # сам собі роль не підвищить
    assert client.delete(f"{url}/{uid}", headers=own["h"]).status_code == 200
    assert client.get(own["url"], headers=guest).status_code in (403, 404)


def test_last_owner_stays(client, own):
    me = f"{own['url']}/members/{own['user_id']}"
    assert client.delete(me, headers=own["h"]).status_code == 422
    assert client.patch(me, headers=own["h"], json={"role": "viewer"}).status_code == 422


def test_password_change(client, own):
    new = secrets.token_urlsafe(12)
    post = lambda old, pw: client.post("/api/auth/password", headers=own["h"], json={"old_password": old, "new_password": pw}).status_code  # noqa: E731
    assert post("не той", new) == 422
    assert post(PASSWORD, "коротко") == 422
    assert post(PASSWORD, new) == 200
    assert client.post("/api/auth/login", data={"username": own["email"], "password": PASSWORD}).status_code == 401


def test_delete_project_needs_exact_name_and_clears_data(client, own):
    client.post(own["url"] + "/ideas", headers=own["h"], json={"title": "Панчохи з равликами", "description": ""})
    assert client.delete(own["url"], headers=own["h"], params={"confirm": "інша"}).status_code == 422
    assert client.delete(own["url"], headers=own["h"], params={"confirm": own["name"]}).status_code == 200
    assert client.get(own["url"], headers=own["h"]).status_code in (403, 404)
    from app.modules.ideas.application.commands import IdeaRow
    with SessionLocal() as s:
        assert s.query(IdeaRow).filter(IdeaRow.project_id == own["id"]).count() == 0


def test_only_owner_deletes(client, project, analyst):
    r = client.delete(f"/api/projects/{project['id']}", headers=analyst, params={"confirm": "Тестовий проєкт"})
    assert r.status_code == 403


def test_idea_test_needs_threshold_and_result(client, own):
    url = own["url"] + "/ideas"
    idea = client.post(url, headers=own["h"], json={"title": "Подарунковий набір", "description": "три пари"}).json()["id"]
    patch = lambda **b: client.patch(f"{url}/{idea}", headers=own["h"], json=b).status_code  # noqa: E731
    assert patch(status="testing") == 422
    assert patch(status="testing", test_threshold="10 передзамовлень за тиждень") == 200
    assert patch(status="confirmed") == 422
    assert patch(status="confirmed", test_result="14 передзамовлень") == 200
    assert client.delete(f"{url}/{idea}", headers=own["h"]).status_code == 200


def test_decision_refused_when_pipeline_does_not_wait(client, own):
    r = client.post(own["url"] + "/decisions", headers=own["h"], json={"gate": "signals", "choice": "approve", "reason": "зарано"})
    assert r.status_code == 422


def test_csv_export_neutralizes_formulas(client, own):
    from app.modules.reporting.application.tables import _safe
    assert _safe("=HYPERLINK(1)") == "'=HYPERLINK(1)" and _safe("звичайний текст") == "звичайний текст" and _safe(-3) == -3
    assert client.get(own["url"] + "/export/signals.csv", headers=own["h"]).status_code == 200
    assert client.get(own["url"] + "/export/users.csv", headers=own["h"]).status_code == 404


def test_estimate_without_data(client, own):
    assert client.get(own["url"] + "/pipeline/estimate", headers=own["h"]).json()["high_usd"] == 0


def test_knowledge_rejects_unknown_file(client, own):
    url = own["url"] + "/knowledge/files"
    assert client.post(url, headers=own["h"], files={"file": ("a.exe", b"MZ")}).status_code == 422
    assert client.post(url, headers=own["h"], files={"file": ("a.pdf", "не pdf".encode())}).status_code == 422
    r = client.post(url, headers=own["h"], files={"file": ("нотатки.md", "Ринок росте".encode())}, data={"kind": "external"})
    assert r.status_code == 200 and r.json()["chars"] == 11


def test_llm_calls_of_foreign_projects_are_hidden(client, project, outsider):
    assert all(c["project_id"] == project["other_id"] for c in client.get("/api/llm/calls", headers=outsider).json())


def test_rate_limit_window():
    from app.shared.ratelimit import allow
    who = secrets.token_hex(4)
    assert [allow("t", who, 2, now=0), allow("t", who, 2, now=1), allow("t", who, 2, now=2)] == [True, True, False]
    assert allow("t", who, 2, now=61)


def test_every_paid_route_is_limited(client):
    """Нова дія з моделлю має потрапити під обмеження частоти. Перелік зведено руками: код не знає, хто викликає модель."""
    from app.shared.ratelimit import _PAID
    routes = {p for p, ms in client.app.openapi()["paths"].items() if "post" in ms}
    paid = ["/chat", "/research", "/research/literature", "/pipeline/run", "/plan/audit/run", "/wave2/pilot", "/ideas/{idea_id}/assess", "/competitors/{competitor_id}/analyze",
            "/knowledge/{doc_id}/check", "/journey/steps/{n}/clarify", "/journey/steps/{n}/materials", "/journey/steps/{n}/meeting", "/journey/steps/{n}/hints/check",
            "/journey/steps/{n}/topics/{topic_id}/objections", "/book/checks", "/book/people", "/book/propositions"]
    base = "/api/projects/{project_id}"
    assert {base + x for x in paid} == {p for p in routes if _PAID.search(p)}


def test_methods_registry_has_sources(client, viewer):
    data = client.get("/api/methods", headers=viewer).json()["methods"]
    assert len(data) >= 20 and all(m["source_url"].startswith("https://") for m in data)


def test_project_is_not_deleted_while_pipeline_runs(client, own, monkeypatch):
    from app.modules.orchestration.application import commands
    monkeypatch.setattr(commands, "is_running", lambda pid: True)
    r = client.delete(own["url"], headers=own["h"], params={"confirm": own["name"]})
    assert r.status_code == 409
    assert client.get(own["url"], headers=own["h"]).status_code == 200


def test_resume_after_budget_pause_starts_new_counter(client, own, monkeypatch):
    """Після паузи через ліміт прогону продовження отримує новий лічильник, інакше воно б одразу спинилося знову."""
    from app.modules.orchestration.application import commands
    monkeypatch.setattr(commands, "_execute", lambda pid: None)
    with SessionLocal() as s:
        row = commands.get_run(s, own["id"])
        row.status, before = "paused", row.generation or 1
        s.commit()
    assert commands.start(own["id"])
    with SessionLocal() as s:
        assert commands.get_run(s, own["id"]).generation == before + 1


def test_refutation_needs_second_reader(monkeypatch):
    """Цитату «проти», яку друга модель не підтвердила, не враховуємо."""
    from types import SimpleNamespace

    from app.modules.prioritization.application import commands as c

    def run(**kw):
        return SimpleNamespace(parsed=c.ConfirmOut(checks=[c.RefutationCheck(index=0, contradicts=True), c.RefutationCheck(index=1, contradicts=False)]))

    monkeypatch.setattr(c, "get_gateway", lambda: SimpleNamespace(run=run))
    frag = {"context": "Як сидять?", "text": "Нормально сидять"}
    found = {"S1": [{"fragment": "F1", "quote": "Нормально сидять"}, {"fragment": "F2", "quote": "Нормально"}], "S2": []}
    out = c.confirm_refutations(found, {"S1": "сповзають", "S2": "тиснуть"}, {"F1": frag, "F2": frag}, 1, None)
    assert [r["fragment"] for r in out["S1"]] == ["F1"] and out["S2"] == []


def test_idea_uses_direct_words(client, own, monkeypatch):
    from types import SimpleNamespace

    from app.modules.ideas.application import commands as c

    frags = {"T07-013": {"respondent": "T07", "text": "Я вплітаю гумку зверху, бо інакше на стрибках вони їдуть."}}
    seen = {}

    def run(**kw):
        seen.update(kw)
        return SimpleNamespace(parsed=c.AssessmentOut(
            said_for=[{"fragment_id": "T07-013", "quote": "Я вплітаю гумку зверху"}, {"fragment_id": "T07-013", "quote": "куплю десять пар"},
                      {"fragment_id": "X-1", "quote": "Я вплітаю гумку зверху"}],
            supporting_signals=["S99"], contradicting_signals=[], data_says="", dna_fit="", competitor_note="", pre_mortem=[], cheapest_test="", unknowns=""))

    monkeypatch.setattr(c, "corpus_context", lambda s, pid: ("корпус", frags))
    monkeypatch.setattr(c, "get_gateway", lambda: SimpleNamespace(run=run))
    idea = client.post(own["url"] + "/ideas", headers=own["h"], json={"title": "Гетри", "description": "з гумкою"}).json()["id"]
    a = client.post(f"{own['url']}/ideas/{idea}/assess", headers=own["h"]).json()["assessment"]
    assert seen["cached_context"] == "корпус"
    assert [q["respondent"] for q in a["said_for"]] == ["T07"] and a["supporting_signals"] == []


def test_competitor_map_tells_its_scale(client, own):
    from app.modules.competitors.application.commands import CompetitorRow

    scores = {"expressiveness": 4, "price_level": 4, "brand_expressiveness": 5, "brand_price_level": 3}
    with SessionLocal() as s:
        s.add_all([CompetitorRow(project_id=own["id"], name="Перший", tier="premium", profile=scores),
                   CompetitorRow(project_id=own["id"], name="Другий", tier="mass", profile={})])
        s.commit()
    data = client.get(own["url"] + "/competitors/map", headers=own["h"]).json()
    assert data["scale"] == [1, 5] and data["missing"] == ["Другий"]
    assert all(1 <= p[axis] <= 5 for p in data["points"] for axis in ("x", "y")) and len(data["points"]) == 2
