"""Шлях від підготовки до рішення: хто що бачить, як завершують теми і що стається, коли рішення змінили."""
import itertools

import pytest

from app.modules.identity.api import Role, create_user, grant
from app.modules.journey.application import decisions, facts, state
from app.modules.journey.infrastructure.models import DecisionRow
from app.modules.projects.api import create_project
from app.shared.db import SessionLocal
from tests.conftest import PASSWORD, login

_n = itertools.count()


@pytest.fixture
def team(client):
    """Двоє засновників і глядач у чистому проєкті."""
    k = next(_n)
    with SessionLocal() as s:
        p = create_project(s, f"Бренд {k}", category="дощовики")
        people = {}
        for who, role in (("first", Role.OWNER), ("second", Role.FOUNDER), ("guest", Role.VIEWER)):
            u = create_user(s, f"{who}{k}@path.local", who, PASSWORD)
            grant(s, u.id, p.id, role)
            people[who] = u.email
    return {"url": f"/api/projects/{p.id}/journey", "id": p.id, **{w: login(client, e) for w, e in people.items()}}


FIRST = {"q1.1": "Триста людей на рік, які повертаються.", "q1.2": "Людина після зміни вдягає одну річ і почувається зібраною.", "q1.3": "Дощовики для побачення.",
         "q1.4": "Для тих, хто ходить пішки щодня.", "q1.5": "Капюшон закриває огляд.", "q1.6": "Не соромимо за тіло.", "q1.7": "Бренд А: бірки.", "q1.8": "Шила сценічні костюми."}
SECOND = {**FIRST, "q1.4": "Усі, хто любить гарні речі."}


def fill(client, team, who, texts, step=1, send=True):
    for q, text in texts.items():
        body = text if isinstance(text, dict) else {"text": text}
        r = client.put(f"{team['url']}/steps/{step}/answers/{q}", json=body, headers=team[who])
        assert r.status_code == 200, r.text
    if send:
        r = client.post(f"{team['url']}/steps/{step}/answers/send", headers=team[who])
        assert r.status_code == 200, r.text


def step(client, team, who="first", n=1):
    return client.get(f"{team['url']}/steps/{n}", headers=team[who]).json()


def decide(client, team, topic, who="first", n=1, **body):
    return client.post(f"{team['url']}/steps/{n}/topics/{topic}/decide", json={"outcome": "agreed", **body}, headers=team[who])


def test_one_step_from_empty_page_to_summary(client, team):
    assert step(client, team)["state"] == "not_prepared"
    fill(client, team, "first", {"q1.1": "Чернетка"}, send=False)
    assert step(client, team)["now"]["button"] == "Продовжити"
    assert client.post(f"{team['url']}/steps/1/answers/send", headers=team["first"]).status_code == 422
    fill(client, team, "first", FIRST)
    assert step(client, team)["state"] == "waiting" and step(client, team, "second")["state"] == "not_prepared"
    fill(client, team, "second", SECOND)
    assert step(client, team)["state"] == "ready"

    m = client.post(f"{team['url']}/steps/1/meeting", headers=team["first"]).json()
    order = [t["id"] for t in m["order"]]
    seen = {}
    for i in range(len(order)):
        v = client.post(f"{team['url']}/steps/1/meeting/move", json={"position": i}, headers=team["second"]).json()["topic"]
        seen[v["id"]] = v
    assert seen["t1.4"]["view"]["verdict"] == "differ" and len({q["who"] for q in seen["t1.4"]["view"]["quotes"]}) == 2
    assert order.index("t1.5") < order.index("t1.4"), "спершу те, де згодні"
    # другий учасник бачить ту саму тему
    assert client.get(f"{team['url']}/steps/1/meeting", headers=team["first"]).json()["position"] == len(order) - 1

    assert decide(client, team, "t1.2", statement="").status_code == 422
    assert decide(client, team, "t1.2", statement="Дощовики, у яких не соромно прийти на побачення").status_code == 200
    assert decide(client, team, "t1.4", outcome="check", statement="Ходять пішки щодня\nКупують раз на три роки\nНе люблять чорне").status_code == 200
    assert decide(client, team, "t1.1", outcome="later").status_code == 200
    out = client.post(f"{team['url']}/steps/1/meeting/close", headers=team["first"]).json()
    assert [len(out[k]) for k in ("agreed", "check", "later")] == [1, 1, 1]
    assert "Дощовики" in out["copy"] and "Повернемось" in out["copy"]
    s1 = step(client, team)
    assert s1["state"] == "after" and "Бракує" in s1["now"]["title"]


def test_other_answers_are_hidden_by_the_server(client, team):
    fill(client, team, "first", {**FIRST, "q1.m2": {"value": 2}})
    for who in ("second", "guest"):
        body = client.get(f"{team['url']}/steps/1/prepare", headers=team[who]).text + client.get(f"{team['url']}/steps/1", headers=team[who]).text
        assert "Триста людей" not in body
    fill(client, team, "second", SECOND)
    m = client.post(f"{team['url']}/steps/1/meeting", headers=team["second"])
    assert "Триста людей" in m.text or any("Триста людей" in client.post(f"{team['url']}/steps/1/meeting/move", json={"position": i}, headers=team["second"]).text for i in range(6))


def test_closed_answer_stays_with_its_author(client, team):
    fill(client, team, "first", {**FIRST, "q1.m2": {"value": 2}, "q1.m3": "Контракт із таємною умовою"})
    fill(client, team, "second", SECOND)
    everything = "".join(client.post(f"{team['url']}/steps/1/meeting", headers=team["second"]).text
                         + client.post(f"{team['url']}/steps/1/meeting/move", json={"position": i}, headers=team["second"]).text for i in range(6))
    assert "таємною" not in everything
    code = lambda who: {h["code"] for h in step(client, team, who)["hints"]}  # noqa: E731
    assert "В1.9" in code("first") and "В1.9" not in code("second"), "закрите число не можна вгадати з чужої вказівки"
    client.post(f"{team['url']}/answers/q1.m2/open", json={"opened": True}, headers=team["first"])
    assert "В1.9" in code("second")


def test_do_not_know_comes_back_when_needed(client, team):
    fill(client, team, "first", {**FIRST, "q1.7": {"unknown": True}, "q1.4": {"unknown": True}})
    fill(client, team, "second", SECOND)
    waiting = {q["question_id"]: q["needed_at"] for q in client.get(f"{team['url']}/open-questions", headers=team["first"]).json()}
    assert waiting == {"q1.4": 2, "q1.7": 6}
    assert [q["question_id"] for q in step(client, team, n=2)["open_questions"]] == ["q1.4"]


def test_changed_decision_marks_only_what_leans_on_it(client, team):
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    decide(client, team, "t1.2", statement="Дощовики на побачення")
    decide(client, team, "t3.1", n=3, statement="Мокро, але гідно")
    decide(client, team, "t4.6", n=4, statement="Знак на обох")
    r = decide(client, team, "t1.2", statement="Парасолі на побачення").json()
    assert {a["topic_id"] for a in r["affected"]} == {"t3.1"}
    three = step(client, team, n=3)
    assert three["state"] == "review" and three["decisions"][0]["statement"] == "Мокро, але гідно", "нічого не переписується саме"
    d = three["decisions"][0]
    assert client.post(f"{team['url']}/decisions/{d['id']}/keep", json={"reason": ""}, headers=team["first"]).status_code == 422
    client.post(f"{team['url']}/decisions/{d['id']}/keep", json={"reason": "Обіцянка не про дощовик"}, headers=team["first"])
    assert step(client, team, n=3)["state"] != "review"
    versions = client.get(f"{team['url']}/steps/1/topics/t1.2/history", headers=team["guest"]).json()
    assert [v["version"] for v in versions] == [2, 1]


def test_dismissed_hint_returns_only_with_new_data(client, team):
    url = f"{team['url']}/sheets/sources"
    client.put(url, json={"data": [{"name": "друзі", "audience": "own"}]}, headers=team["first"])
    codes = lambda: [h["code"] for h in step(client, team)["hints"]]  # noqa: E731
    assert codes()[0] == "В1.7", "стоп іде першим"
    assert client.post(f"{team['url']}/steps/1/hints/В1.7/dismiss", json={"reason": " "}, headers=team["first"]).status_code == 422
    client.post(f"{team['url']}/steps/1/hints/В1.7/dismiss", json={"reason": "Незнайомих шукаємо через партнера"}, headers=team["first"])
    assert "В1.7" not in codes() and step(client, team)["dismissed"][0]["reason"].startswith("Незнайомих")
    client.put(url, json={"data": [{"name": "друзі", "audience": "own"}, {"name": "підписники", "audience": "own"}]}, headers=team["first"])
    assert "В1.7" in codes()


def test_model_hint_disappears_when_text_is_fixed(client, team):
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    assert step(client, team)["model"]["needed"]
    found = client.post(f"{team['url']}/steps/1/hints/check", headers=team["first"]).json()
    assert next(h for h in found if h["code"] == "В1.1")["quote"].startswith("Усі, хто")
    assert not step(client, team)["model"]["needed"], "за те саме двічі не платимо"
    fill(client, team, "second", {"q1.4": "Для тих, хто їздить велосипедом."})
    assert "В1.1" not in {h["code"] for h in step(client, team)["hints"]}


def test_decision_point_opens_only_after_own_opinions(client, team):
    url = f"{team['url']}/steps/5"
    for who in ("first", "second"):
        fill(client, team, who, {"q5.1": "Десять", "q5.2": {"value": 12}, "q5.3": {"value": 50000}, "q5.4": "Якщо за пів року не продамо половину"}, step=5)
    m = client.post(f"{url}/meeting", headers=team["first"]).json()
    last = len(m["order"]) - 1
    assert m["order"][last]["id"] == "t5.10"
    topic = client.post(f"{url}/meeting/move", json={"position": last}, headers=team["first"]).json()["topic"]
    assert topic["evidence"] is None and not topic["opinions"]["open"]
    assert decide(client, team, "t5.10", n=5, option="go", reason="Готові").status_code == 409
    client.post(f"{url}/topics/t5.10/opinion", json={"text": "Страшно, але йдемо", "option": "go"}, headers=team["first"])
    topic = client.get(f"{url}/meeting", headers=team["second"]).json()["topic"]
    assert "Страшно" not in str(topic), "чужої думки не видно, поки немає власної"
    client.post(f"{url}/topics/t5.10/opinion", json={"text": "Зменшити партію", "option": "smaller"}, headers=team["second"])
    topic = client.get(f"{url}/meeting", headers=team["second"]).json()["topic"]
    assert len(topic["opinions"]["items"]) == 2 and topic["evidence"] is not None
    assert decide(client, team, "t5.10", n=5, option="go").status_code == 422, "без причини рішення не записуємо"


def test_viewer_only_looks(client, team, outsider):
    assert client.get(team["url"], headers=team["guest"]).status_code == 200
    for method, path, body in (("put", "/steps/1/answers/q1.1", {"text": "я"}), ("post", "/steps/1/meeting", None), ("put", "/sheets/values", {"data": []}),
                               ("post", "/steps/1/topics/t1.2/decide", {"outcome": "agreed", "statement": "x"})):
        assert client.request(method, team["url"] + path, json=body, headers=team["guest"]).status_code == 403
    assert client.get(team["url"], headers=outsider).status_code == 403


def test_single_founder_gets_questions_from_the_skeptic(client):
    with SessionLocal() as s:
        p = create_project(s, "Одна людина")
        u = create_user(s, "solo@path.local", "solo", PASSWORD)
        grant(s, u.id, p.id, Role.OWNER)
    solo = {"url": f"/api/projects/{p.id}/journey", "first": login(client, "solo@path.local")}
    fill(client, solo, "first", FIRST)
    assert step(client, solo)["state"] == "ready", "чекати нема на кого"
    view = client.post(f"{solo['url']}/steps/1/meeting", headers=solo["first"]).json()["topic"]["view"]
    assert view["verdict"] == "solo" and view["note"].endswith("?")


def test_skipped_step_is_a_hint_not_a_lock(client, team):
    fill(client, team, "first", {"q4.1": {"value": [{"name": "Корсо", "meaning": "вулиця"}]}}, step=4)
    fill(client, team, "second", {"q4.1": {"value": [{"name": "Краплі", "meaning": "дощ"}]}}, step=4)
    path = client.get(team["url"], headers=team["first"]).json()
    assert path["current"] == 4
    four = step(client, team, n=4)
    assert four["state"] == "ready" and {"Ш.1", "Ш.2", "Ш.3"} <= {h["code"] for h in four["hints"]}


def test_whole_path_is_seen_before_it_begins(client, team):
    """Порожній проєкт: ще ніхто нічого не робив, а вміст усіх одинадцяти кроків уже видно."""
    m = client.get(f"{team['url']}/map", headers=team["first"]).json()
    assert [x["n"] for x in m["steps"]] == list(range(1, 12)) and m["current"] == 1
    for x in m["steps"]:
        assert x["goal"] and x["questions"] and x["topics"] and x["work"] and x["minimum"] and x["after"]["out"], x["n"]
        assert all(q["text"] and q["why"] and not q["done"] for q in x["questions"]) and all(t["ask"] and t["outcome"] is None for t in x["topics"])
        same = step(client, team, n=x["n"])
        assert [q["id"] for q in same["questions"]] == [q["id"] for q in x["questions"]] and same["topics"] == x["topics"]
    host_only = [q for x in client.get(f"{team['url']}/map", headers=team["second"]).json()["steps"] for q in x["questions"] if q["host"]]
    assert host_only and not any(q["can"] for q in host_only), "запитання ведучого видно всім, а відповідає лише ведучий"


def test_step_ahead_points_to_where_the_team_is(client, team):
    six = step(client, team, n=6)["now"]
    assert six["ahead"] and six["to"] == "step:1" and six["other"]["to"] == "prepare", "головне зараз на іншому кроці, але почати тут не заборонено"
    assert "партію" in step(client, team, n=9)["now"]["title"]
    assert step(client, team, n=1)["now"]["to"] == "prepare"
    fill(client, team, "first", {"q6.2": "Переправа"}, step=6, send=False)
    assert step(client, team, n=6)["now"]["button"] == "Продовжити", "розпочате не ховаємо"


def test_map_marks_only_own_answers(client, team):
    fill(client, team, "first", {"q1.3": "Дощовики для побачення."}, send=False)
    done = lambda who: [q["id"] for q in client.get(f"{team['url']}/map", headers=team[who]).json()["steps"][0]["questions"] if q["done"]]  # noqa: E731
    assert done("first") == ["q1.3"] and done("second") == []
    assert "Дощовики для побачення" not in client.get(f"{team['url']}/map", headers=team["second"]).text


def test_steps_after_eight_wait_for_the_batch(client, team):
    menu = lambda: client.get(team["url"], headers=team["first"]).json()["steps"]  # noqa: E731
    assert [x["n"] for x in menu()] == list(range(1, 12))
    assert [x["n"] for x in menu() if x["later"]] == [9, 10, 11]
    with SessionLocal() as s:
        s.add(DecisionRow(project_id=team["id"], step=8, topic_id="t8.5", slot="batch_decision", outcome="agreed", statement="замовляємо", option="order", refs=[], objections=[], stale=[]))
        s.commit()
    assert not any(x["later"] for x in menu())


def test_idea_must_survive_a_night(client, team):
    from datetime import timedelta

    decide(client, team, "t6.1", n=6, statement="Остання переправа дня")
    with SessionLocal() as s:
        d = decisions.by_slot(s, team["id"], "concept")
        assert not decisions.slept(d)
        d.created_at = decisions.aware(d.created_at) - timedelta(hours=9)
        s.commit()
        assert decisions.slept(d) and facts.own(s, team["id"])["concept_slept"]


def test_sheet_checks_its_fields(client, team):
    put = lambda key, data: client.put(f"{team['url']}/sheets/{key}", json={"data": data}, headers=team["first"])  # noqa: E731
    assert put("criteria", [{"name": str(i)} for i in range(6)]).status_code == 422
    assert put("makers", [{"name": "Цех", "price": "триста"}]).status_code == 422
    assert put("traces", [{"person": "F07", "seen": "6 пар"}]).status_code == 422, "без згоди людини слід не додаємо"
    assert put("traces", [{"person": "F07", "seen": "6 пар", "consent": True, "clean": True}]).status_code == 200
    r = put("makers", [{"name": "Цех", "price": "1 250,50"}, {"name": ""}]).json()
    assert r["data"] == [{"name": "Цех", "price": 1250.5}]
    assert put("nothing", []).status_code == 404


def test_results_wait_for_the_forecast(client, team):
    assert not step(client, team, n=2)["results_open"]
    fill(client, team, "first", {"q2.1": {"value": [{"statement": "Скажуть, що капюшон заважає", "probability": 0.8}]}, "q2.2": {"value": 1200}, "q2.3": "Схожі: А"}, step=2)
    assert step(client, team, n=2)["results_open"] and not step(client, team, "second", 2)["results_open"]
    got = client.get(f"{team['url']}/forecasts", headers=team["second"]).json()["items"]
    assert got == [], "чужий прогноз не підказує свій"
    f = client.get(f"{team['url']}/forecasts", headers=team["first"]).json()["items"][0]
    client.post(f"{team['url']}/forecasts/{f['id']}", json={"came_true": False, "happened": "Казали про довжину"}, headers=team["first"])
    assert client.get(f"{team['url']}/forecasts", headers=team["first"]).json()["accuracy"]["brier"] == pytest.approx(0.64)


def test_documents_suggest_answers(client, team):
    text = "Для кого цей бренд: для людей, які ходять пішки щодня і точно не для тих, кому треба на один вечір."
    r = client.post(f"{team['url']}/steps/1/materials", files={"file": ("idea.md", text.encode())}, headers=team["first"])
    assert r.status_code == 200 and all(m["quote"] in text for m in r.json()["matches"])
    assert client.post(f"{team['url']}/steps/1/materials", files={"file": ("a.exe", b"x")}, headers=team["first"]).status_code == 422


def test_deeper_cards_are_never_a_debt(client, team):
    before = step(client, team)
    client.put(f"{team['url']}/steps/1/answers/Г1.1", json={"text": "Я з родини швачок"}, headers=team["first"])
    after = step(client, team)
    assert (before["state"], [h["code"] for h in before["hints"]]) == (after["state"], [h["code"] for h in after["hints"]])


def test_state_words_cover_every_state():
    assert set(state.WORDS) == {"not_prepared", "data", "waiting", "ready", "meeting", "after", "done", "review", "more"}
