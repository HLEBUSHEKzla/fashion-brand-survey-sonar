"""Хто що бачить до власної відповіді, що лишається закритим і як повертаються до завершеної зустрічі."""
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.modules.journey.application import answers, decisions, facts, grounds, hints
from app.modules.journey.infrastructure.models import AnswerRow, DismissedHintRow, FindingRow, ForecastRow, MeetingRow
from app.modules.journey.infrastructure.templates import base_steps, ground_rules
from app.modules.llm import api as llm
from app.modules.research.api import search
from app.shared.db import SessionLocal
from tests.test_path import FIRST, SECOND, decide, fill, step, team  # noqa: F401

SECRET = "Триста людей"  # слова першого засновника, яких другий ще не має бачити


def meet(client, t, who="first", n=1, **body):
    return client.post(f"{t['url']}/steps/{n}/meeting", json=body, headers=t[who])


def go(client, t, topic, who="first", n=1):
    m = client.get(f"{t['url']}/steps/{n}/meeting", headers=t[who]).json()
    at = [x["id"] for x in m["order"]].index(topic)
    return client.post(f"{t['url']}/steps/{n}/meeting/move", json={"position": at}, headers=t[who]).json()["topic"]


def everything(client, t, who, n=1):
    """Усі адреси, з яких могли б витекти чужі слова."""
    book = f"/api/projects/{t['id']}/book"
    urls = [t["url"], *(f"{t['url']}{x}" for x in (f"/steps/{n}", f"/steps/{n + 1}", f"/steps/{n}/prepare", f"/steps/{n}/meeting", f"/steps/{n}/summary", "/open-questions", "/forecasts", "/packs")), book, f"{book}/names"]
    return "\n".join(client.get(u, headers=t[who]).text for u in urls)


@pytest.fixture
def calls(monkeypatch):
    """Скільки разів і з чим зверталися до моделі."""
    seen, gate = [], llm.get_gateway()
    real = gate.run
    monkeypatch.setattr(gate, "run", lambda **kw: seen.append(kw) or real(**kw))
    return seen


def test_meeting_opens_after_own_answers(client, team):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.7": {"unknown": True}})
    assert meet(client, team).status_code == 200, "хто надіслав, може почати"
    url = f"{team['url']}/steps/1/meeting"
    for who in ("second", "guest"):
        r = client.get(url, headers=team[who])
        assert r.status_code == 409 and SECRET not in r.text
    assert "Спершу надішли" in client.get(url, headers=team["second"]).json()["detail"]
    assert meet(client, team, "second").status_code == 409
    assert client.post(f"{url}/move", json={"position": 0}, headers=team["second"]).status_code == 409
    now = step(client, team, "second")["now"]
    assert (now["title"], now["to"]) == ("Зустріч уже почалася", "prepare")
    assert SECRET not in everything(client, team, "second") + everything(client, team, "guest")
    assert client.get(f"{team['url']}/open-questions", headers=team["second"]).json() == [], "чуже «не знаю» теж відповідь"
    fill(client, team, "second", SECOND)
    for who in ("second", "guest"):
        assert client.get(url, headers=team[who]).status_code == 200
    assert [q["mine"] for q in client.get(f"{team['url']}/open-questions", headers=team["second"]).json()] == [False]


def test_quotes_of_the_model_wait_for_own_answers(client, team):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.4": "Для всіх, хто любить перламутрове."})
    found = client.post(f"{team['url']}/steps/1/hints/check", headers=team["first"]).json()
    assert "перламутрове" in str(found)
    assert "перламутрове" not in everything(client, team, "second") + everything(client, team, "guest")
    fill(client, team, "second", FIRST)
    assert "перламутрове" in client.get(f"{team['url']}/steps/1", headers=team["second"]).text


def test_model_hint_needs_both_quotes(client, team):  # noqa: F811
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    with SessionLocal() as s:
        s.add(FindingRow(project_id=team["id"], step=1, code="В1.3", quote="Дощовики для побачення", note="Різне. Порівняйте: «Усі, хто любить гарні речі»"))
        s.add(FindingRow(project_id=team["id"], step=1, code="В1.2", quote="Такого ніхто не писав", note=""))
        s.commit()
    seen = {h["code"]: h for h in step(client, team)["hints"]}
    assert (seen["В1.3"]["second_quote"], seen["В1.3"]["note"]) == ("Усі, хто любить гарні речі", "Різне.")
    assert "В1.2" not in seen, "цитати немає — вказівки немає"
    fill(client, team, "second", {"q1.4": "Для велосипедистів."})
    assert "В1.3" not in {h["code"] for h in step(client, team)["hints"]}


def test_dismissed_private_hint_stays_private(client, team):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.m2": {"value": 2}})
    fill(client, team, "second", SECOND)
    mine = next(h for h in step(client, team)["hints"] if h["code"] == "В1.9")
    assert mine["only_you"]
    r = client.post(f"{team['url']}/steps/1/hints/В1.9/dismiss", json={"reason": "Маю заощадження"}, headers=team["first"])
    assert r.status_code == 200
    with SessionLocal() as s:
        row = s.scalar(select(DismissedHintRow).where(DismissedHintRow.project_id == team["id"]))
        assert "money_month_min" not in row.facts, "число не потрапляє навіть у запис"
        assert hints.put_aside(s, team["id"]) == [] and hints.rejected_share(s, team["id"]) == []
    own = step(client, team)
    assert "В1.9" not in {h["code"] for h in own["hints"]} and own["dismissed"][0]["only_you"] and "через 2" in own["dismissed"][0]["text"]
    for who in ("second", "guest"):
        assert "заощадження" not in everything(client, team, who) and step(client, team, who)["dismissed"] == []
    assert "заощадження" not in client.get(f"/api/projects/{team['id']}/book", headers=team["first"]).text


def test_old_private_dismissals_are_recognised(client, team):  # noqa: F811
    """Записи, зроблені до цієї позначки, теж не показують чужого числа."""
    with SessionLocal() as s:
        uid = next(p["user_id"] for p in answers.participants(s, team["id"]) if p["name"] == "first")
        s.add(DismissedHintRow(project_id=team["id"], code="В1.9", basis="x", facts={"money_month_min": 2}, reason="Маю заощадження", user_id=uid))
        s.commit()
    assert step(client, team, "second")["dismissed"] == [] and len(step(client, team)["dismissed"]) == 1


def test_reminder_is_read_by_each_person(client, team):  # noqa: F811
    codes = lambda who: {h["code"] for h in step(client, team, who)["hints"]}  # noqa: E731
    assert "В1.10" in codes("first")
    assert client.post(f"{team['url']}/steps/1/hints/В1.10/seen", headers=team["first"]).status_code == 200
    assert "В1.10" not in codes("first") and "В1.10" in codes("second")
    assert step(client, team)["dismissed"] == [], "«Зрозуміло» — не відмова"
    client.put(f"{team['url']}/sheets/sources", json={"data": [{"name": "друзі", "audience": "own"}]}, headers=team["first"])
    assert client.post(f"{team['url']}/steps/1/hints/В1.7/seen", headers=team["first"]).status_code == 404, "справжню вказівку так не прибрати"


def test_skipped_step_hint_goes_when_the_step_is_filled(client, team):  # noqa: F811
    lack = lambda: next((h for h in step(client, team, n=2)["hints"] if h["code"] == "Ш.1"), None)  # noqa: E731
    first = lack()
    assert "ідея одним реченням" in first["text"]
    decide(client, team, "t1.2", statement="Дощовики для побачення")
    assert "ідея одним реченням" not in lack()["text"]
    client.post(f"{team['url']}/steps/2/hints/Ш.1/dismiss", json={"reason": "Анкета вже на папері"}, headers=team["first"])
    assert lack() is None
    assert step(client, team, n=2)["dismissed"][0]["text"].startswith("На кроці")
    book = client.get(f"/api/projects/{team['id']}/book", headers=team["first"]).json()
    aside = next(p for p in book["pages"] if p["key"] == "aside")
    assert aside["blocks"][0]["table"]["rows"][0][1:] == ["Анкета вже на папері", "first"]
    assert "aside" not in [p["key"] for p in client.get(f"/api/projects/{team['id']}/book?view=investor", headers=team["first"]).json()["pages"]]


def test_new_answers_after_sending_wait_to_be_sent(client, team):  # noqa: F811
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    fill(client, team, "first", {"q1.p5": {"text": "Вуличний духовий оркестр"}, "Г1.1": "Я з родини швачок"}, send=False)
    mine = {q["id"]: q["answer"] for k in ("questions", "deeper") for q in client.get(f"{team['url']}/steps/1/prepare", headers=team["first"]).json()[k]}
    assert not mine["q1.p5"]["sent"] and not mine["Г1.1"]["sent"] and mine["q1.1"]["sent"]
    assert "оркестр" not in everything(client, team, "second")
    client.post(f"{team['url']}/steps/1/answers/send", headers=team["first"])
    meet(client, team)
    assert "оркестр" in str(go(client, team, "t1.3", "second"))
    m = client.get(f"{team['url']}/steps/1/meeting", headers=team["second"]).json()
    assert m["deeper"][0]["items"][0]["text"] == "Я з родини швачок"
    book = client.get(f"/api/projects/{team['id']}/book", headers=team["second"]).json()
    assert any("родини швачок" in str(b) and b["ground_label"] == "думка, ще не рішення" for p in book["pages"] for b in p["blocks"])


def test_question_added_later_asks_only_for_itself(client, team):  # noqa: F811
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    with SessionLocal() as s:
        for a in s.scalars(select(AnswerRow).where(AnswerRow.project_id == team["id"], AnswerRow.question_id == "q1.8")):
            s.delete(a)
        s.commit()
    s1 = step(client, team)
    assert (s1["state"], s1["now"]["to"]) == ("more", "prepare") and "1 нове запитання" in s1["now"]["title"]
    assert meet(client, team).status_code == 200, "решту вже видно, зустріч не замикається"
    fill(client, team, "second", {"q1.8": "Маю друкарню"})
    assert "друкарню" not in everything(client, team, "first"), "на нове запитання спершу власна відповідь"
    fill(client, team, "first", {"q1.8": "Шила костюми"})
    assert "друкарню" in str(go(client, team, "t1.1")["answers"]) + str([go(client, team, t["id"]) for t in client.get(f"{team['url']}/steps/1/meeting", headers=team["first"]).json()["order"]])


def test_closed_meeting_continues_on_the_wanted_topic(client, team, calls):  # noqa: F811
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    meet(client, team)
    decide(client, team, "t1.2", statement="Дощовики для побачення")
    client.post(f"{team['url']}/steps/1/meeting/close", headers=team["first"])
    compared = len(calls)
    m = client.get(f"{team['url']}/steps/1/meeting", headers=team["first"]).json()
    assert m["closed"] and m["price"] == 0
    m = meet(client, team, "second", topic="t1.4").json()
    assert (m["closed"], m["topic"]["id"]) == (False, "t1.4") and m["topic"]["view"]["verdict"] == "differ"
    assert len(calls) == compared, "за те саме порівняння вдруге не платимо"
    assert next(t for t in m["order"] if t["id"] == "t1.2")["outcome"] == "agreed"
    client.post(f"{team['url']}/steps/1/meeting/close", headers=team["first"])
    fill(client, team, "second", {"q1.4": "Для тих, хто ходить пішки щодня."})
    assert step(client, team)["meeting_price"] > 0
    m = meet(client, team, topic="t1.4").json()
    assert m["topic"]["view"]["verdict"] == "agree"
    assert {d["topic"] for d in _docs(calls[-1])} == {"t1.4"}, "порівнюємо лише те, що змінилося"
    with SessionLocal() as s:
        assert len(list(s.scalars(select(MeetingRow).where(MeetingRow.project_id == team["id"])))) == 1


def _docs(call):
    import re

    return [{"topic": t} for t in re.findall(r'topic="([^"]+)"', call["user"])]


def test_quotes_leave_when_the_answer_changes(client, team):  # noqa: F811
    fill(client, team, "first", FIRST)
    fill(client, team, "second", SECOND)
    meet(client, team)
    assert "Усі, хто" in str(go(client, team, "t1.4")["view"])
    fill(client, team, "second", {"q1.4": "Для тих, хто ходить пішки щодня."})
    view = client.get(f"{team['url']}/steps/1/meeting", headers=team["first"]).json()["topic"]["view"]
    assert view["changed"] and "Усі, хто" not in str(view)
    assert meet(client, team, topic="t1.4", again=True).json()["topic"]["view"]["verdict"] == "agree"


def test_one_answer_is_not_an_agreement(client, team, calls):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.6": "Не соромимо за тіло."})
    fill(client, team, "second", {**SECOND, "q1.6": {"unknown": True}})
    meet(client, team)
    assert go(client, team, "t1.5")["view"]["verdict"] == "one"
    assert "t1.5" not in {d["topic"] for d in _docs(calls[-1])}


def test_choice_and_words_are_both_compared(client, team, calls):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.p6": {"value": ["1"], "text": "на горищі старої пошти"}})
    fill(client, team, "second", {**SECOND, "q1.p6": {"value": ["1"], "text": "у скляній вежі біля траси"}})
    options = next(q for q in client.get(f"{team['url']}/steps/1/prepare", headers=team["first"]).json()["questions"] if q["id"] == "q1.p6")["options"]
    for who in ("first", "second"):
        fill(client, team, who, {"q1.p6": {"value": [options[0]["id"]]}})
    meet(client, team)
    assert "t1.3" in {d["topic"] for d in _docs(calls[-1])} and "на горищі" in calls[-1]["user"]
    view = go(client, team, "t1.3")["view"]
    assert view["verdict"] == "differ" and "Збіглося" in view["note"]


def test_objections_wait_for_every_opinion(client, team):  # noqa: F811
    for who in ("first", "second"):
        fill(client, team, who, {"q5.1": "Десять", "q5.2": {"value": 12}, "q5.3": {"value": 50000}, "q5.4": "Якщо не продамо половину"}, step=5)
    meet(client, team, n=5)
    url = f"{team['url']}/steps/5/topics/t5.10"
    client.post(f"{url}/opinion", json={"text": "Страшно, але йдемо", "option": "go"}, headers=team["first"])
    assert client.post(f"{url}/objections", headers=team["first"]).status_code == 409
    r = decide(client, team, "t5.10", n=5, outcome="check", statement="")
    assert r.status_code == 422 and "що саме перевіряєте" in r.json()["detail"]


def test_ground_is_counted_not_claimed(client, team):  # noqa: F811
    r = decide(client, team, "t2.2", n=2, statement="Капюшон заважає всім").json()
    assert r["ground"] == "assumption", "людей ще не слухали"
    r = decide(client, team, "t2.2", n=2, statement="Капюшон заважає всім", ground="people_said")
    assert r.status_code == 422 and "Від людей" in r.json()["detail"]
    assert decide(client, team, "t5.1", n=5, statement="700 грн").json()["ground"] == "we_decided"
    assert decide(client, team, "t1.2", statement="Дощовики", ground="assumption").json()["ground"] == "assumption", "обережніше — можна завжди"


def test_every_claimed_ground_has_a_rule(client, team):  # noqa: F811
    """Нова тема з «люди сказали» чи «порахували» мусить пояснити, за яких даних це правда."""
    claimed = {t.slot: t for x in base_steps() for t in x.topics if t.ground in ("people_said", "calculated")}
    assert set(claimed) <= set(ground_rules()), "додай правило в templates/grounds.yaml"
    with SessionLocal() as s:
        known = facts.gather(s, team["id"])
        for slot, t in claimed.items():
            assert grounds.counted_for(t, known) in ("assumption", "we_decided"), f"{slot}: у порожньому проєкті даних немає"


def test_do_not_know_is_asked_where_it_is_needed(client, team):  # noqa: F811
    fill(client, team, "first", {**FIRST, "q1.7": {"unknown": True}})
    fill(client, team, "second", SECOND)
    lack = lambda who: [m["text"] for m in step(client, team, who, 6)["minimum"] if not m["ok"]]  # noqa: E731
    assert any("відповідь на" in x for x in lack("first"))
    q = next(q for q in step(client, team, n=6)["open_questions"])
    assert q["mine"] and q["needed_at"] == 6
    topic = next(q["topic"] for q in client.get(f"{team['url']}/steps/1/prepare", headers=team["first"]).json()["questions"] if q["id"] == "q1.7")
    decide(client, team, topic, statement="Відрізняємось бірками")
    assert not any("відповідь на" in x for x in lack("first")), "вирішили разом — питати більше нема про що"


def test_unknown_audience_never_blocks(client, team):  # noqa: F811
    for who in ("first", "second"):
        fill(client, team, who, {**FIRST, "q1.4": {"unknown": True}})
    assert not any(h["code"] == "В1.15" for h in step(client, team, "guest", 2)["hints"])
    hint = next(h for h in step(client, team)["hints"] if h["code"] == "В1.15")
    assert hint["to"] == "sheet:sources" and hint["level"] == "note"
    client.put(f"{team['url']}/sheets/sources", json={"data": [{"name": "районна спільнота", "audience": "strangers"}]}, headers=team["first"])
    assert "В1.15" not in {h["code"] for h in step(client, team)["hints"]}
    meet(client, team)
    r = decide(client, team, "t1.4", outcome="check", statement="Ще не знаємо. Першими слухаємо тих, хто ходить пішки")
    assert r.status_code == 200 and r.json()["ground"] == "assumption"
    lack = {m["text"] for m in step(client, team)["minimum"] if not m["ok"]}
    assert not any("здогад" in x for x in lack), "крок 1 на цьому не застрягає"
    fill(client, team, "first", {"q3.1": "Чесність", "q3.2": "Бабуся", "q3.3": "Спокій", "q3.4": "Перший", "q3.5": "Дякуємо"}, step=3)
    m = meet(client, team, n=3).json()
    marks = {t["id"]: go(client, team, t["id"], n=3)["on_guess"] for t in m["order"]}
    assert any(marks.values()), "теми, що спираються на аудиторію, позначено"
    leaning = next(t for t, x in marks.items() if x)
    assert decide(client, team, leaning, n=3, statement="Поки так").status_code == 200, "позначка нічого не забороняє"


def test_still_like_it_after_a_night(client, team):  # noqa: F811
    d = decide(client, team, "t6.1", n=6, statement="Остання переправа дня").json()
    url = f"{team['url']}/decisions/{d['id']}/still"
    assert client.post(url, headers=team["first"]).status_code == 409
    with SessionLocal() as s:
        row = decisions.by_slot(s, team["id"], "concept")
        row.created_at = decisions.aware(row.created_at) - timedelta(hours=9)
        s.add(MeetingRow(project_id=team["id"], step=6, order=["t6.1"], position=0, views={}, closed_at=row.created_at))
        s.commit()
    now = step(client, team, n=6)["now"]
    assert now["title"] == "Досі подобається?" and now["text"] == "Остання переправа дня" and now["other"]["to"] == "topic:t6.1"
    assert client.post(f"{team['url']}{'/' + now['to'].replace('still:', 'decisions/')}/still", headers=team["guest"]).status_code == 403
    assert client.post(url, headers=team["second"]).status_code == 200
    assert step(client, team, n=6)["now"]["title"] != "Досі подобається?"


def test_situation_pack_adds_questions(client, team):  # noqa: F811
    packs = {p["id"]: p for p in client.get(f"{team['url']}/packs", headers=team["first"]).json()}
    assert packs["public_person"]["kind"] == "situation" and not packs["public_person"]["active"] and packs["public_person"]["steps"] == [2, 4]
    ask = lambda: {q["id"] for q in client.get(f"{team['url']}/steps/4/prepare", headers=team["first"]).json()["questions"]}  # noqa: E731
    assert "q4.p1" not in ask()
    got = client.put(f"{team['url']}/packs", json={"ids": ["public_person"]}, headers=team["first"])
    assert got.status_code == 200 and next(p for p in got.json() if p["id"] == "public_person")["active"]
    assert "q4.p1" in ask()
    assert client.put(f"{team['url']}/packs", json={"ids": ["вигаданий"]}, headers=team["first"]).status_code == 422
    assert client.put(f"{team['url']}/packs", json={"ids": []}, headers=team["guest"]).status_code == 403
    client.put(f"{team['url']}/packs", json={"ids": []}, headers=team["first"])
    assert "q4.p1" not in ask()


def test_i_do_not_know_is_not_a_forecast(client, team):  # noqa: F811
    rest = {"q2.2": {"value": 1200}, "q2.3": "Схожі: А"}
    fill(client, team, "first", {"q2.1": {"unknown": True}, **rest}, step=2)
    assert not step(client, team, n=2)["results_open"]
    fill(client, team, "first", {"q2.1": {"value": [{"statement": "Капюшон заважає", "probability": 0.8}]}}, step=2)
    assert step(client, team, n=2)["results_open"]
    with SessionLocal() as s:
        assert len(list(s.scalars(select(ForecastRow).where(ForecastRow.project_id == team["id"])))) == 1
    bad = client.put(f"{team['url']}/steps/2/answers/q2.1", json={"value": [{"statement": "x", "probability": 7}]}, headers=team["first"])
    assert bad.status_code == 422


def test_bought_is_never_more_than_promised(client, team):  # noqa: F811
    put = lambda **row: client.put(f"{team['url']}/sheets/own_correction", json={"data": row}, headers=team["first"])  # noqa: E731
    r = put(promised=10, bought=12)
    assert r.status_code == 422 and "більше" in r.json()["detail"]
    assert put(promised=10, bought=3).status_code == 200


def test_old_brand_text_is_material_not_a_decision(client, team):  # noqa: F811
    with SessionLocal() as s:
        from app.modules.projects.infrastructure.models import ProjectRow

        p = s.get(ProjectRow, team["id"])
        p.brand_dna, p.research_goals = "Дощовики, у яких не соромно.", "Чому не купують удруге"
        s.commit()
    s1 = step(client, team)
    assert [x["text"] for x in s1["had"]] == ["Дощовики, у яких не соромно.", "Чому не купують удруге"] and s1["decisions"] == []
    decide(client, team, "t1.2", statement="Дощ не скасовує вечір")
    assert step(client, team)["had"] == []


def test_closed_words_never_leave_in_a_web_query(client, team, calls):  # noqa: F811
    """Закриту й ненадіслану відповідь бачить лише перевірка запиту в мережу, і вона такий запит спиняє."""
    text = "шиємо підкладку з бавовни та льону для дощовика"
    fill(client, team, "first", {"q1.m3": text}, send=False)
    decide(client, team, "t1.2", statement="Плащ, у якому хочеться вийти під зливу")
    with SessionLocal() as s:
        for query in ("як шиємо підкладку з бавовни та льону", "плащ у якому хочеться вийти"):
            with pytest.raises(ValueError, match="дослівна цитата"):
                search(s, team["id"], query)
        assert calls == [], "до мережі не дійшло"
        assert search(s, team["id"], "властивості тканин для дощовиків")["query"]
    assert "бавовни" not in everything(client, team, "second") + everything(client, team, "guest")
    asks = [p for p in Path(answers.__file__).parents[3].rglob("*.py") if 'collect(s, "PrivateTexts"' in p.read_text(encoding="utf-8")]
    assert [p.name for p in asks] == ["literature.py"], "ці тексти ні для чого іншого"
