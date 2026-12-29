"""Назви, платформа, книга, перевірка текстів і чат, який відповідає з книги."""
import io

import pytest
from docx import Document

from app.modules.brandbook.infrastructure.models import DraftRow
from app.modules.journey.application import facts
from app.modules.projects.api import get_context
from app.shared.db import SessionLocal
from tests.test_path import decide, fill, team  # noqa: F401

PLAT = {"q3.1": "Чесність", "q3.2": "Бабуся перешивала пальто.", "q3.3": "Спокій, дощ, ремесло", "q3.4": "Перший.", "q3.5": "Дякуємо, замінимо."}


@pytest.fixture
def book(team):  # noqa: F811
    return {**team, "book": f"/api/projects/{team['id']}/book"}


def put_sheet(client, t, key, data):
    r = client.put(f"{t['url']}/sheets/{key}", json={"data": data}, headers=t["first"])
    assert r.status_code == 200, r.text


def make_platform(client, t):
    for topic, n, text in (("t1.2", 1, "Дощовики, у яких не соромно на побачення."), ("t1.5", 1, "Не соромимо за тіло.\nНе лякаємо погодою."), ("t3.1", 3, "Дощ більше не скасовує вечір.")):
        assert decide(client, t, topic, n=n, statement=text).status_code == 200
    put_sheet(client, t, "voice", {"tone": "Спокійно, з усмішкою", "no_words": "розкішний, ексклюзив", "crisis": "Дякуємо, розберемось сьогодні."})
    put_sheet(client, t, "values", [{"name": n, "action": a, "touchpoint": "product"} for n, a in (("Чесність", "пишемо, де річ промокає"), ("Ремесло", "показуємо шви"), ("Турбота", "лагодимо рік"))])


def test_names_open_together(client, book):
    lists = {"first": [{"name": "Корсо", "meaning": "Вулиця для прогулянок"}, {"name": "Злива", "meaning": "Просто дощ"}], "second": [{"name": "корсо", "meaning": "Хода"}, {"name": "Капюшон", "meaning": ""}]}
    fill(client, book, "first", {"q4.1": {"value": lists["first"]}}, step=4)
    assert client.get(f"{book['book']}/names", headers=book["second"]).json()["names"] == []
    fill(client, book, "second", {"q4.1": {"value": lists["second"]}}, step=4)
    got = client.get(f"{book['book']}/names", headers=book["second"]).json()["names"]
    assert [x["name"] for x in got] == ["Корсо", "Злива", "Капюшон"]
    assert got[0]["authors"] == ["first", "second"] and "Хода" in got[0]["meaning"]


def test_name_checks_and_facts(client, book):
    url, me = f"{book['book']}/names", book["first"]
    ids = {}
    for n in ("Тавіра", "Корсо"):
        ids[n] = next(x["id"] for x in client.post(url, json={"name": n}, headers=me).json()["names"] if x["name"] == n)
    known = lambda: _facts(book["id"])  # noqa: E731
    client.patch(f"{url}/{ids['Тавіра']}", json={"status": "main"}, headers=me)
    f = known()
    assert (f["name_chosen"], f["name_checks"], f["names_checked"]) == ("Тавіра", 0, 0)
    assert client.put(f"{url}/{ids['Тавіра']}/checks/exact", json={"result": "maybe"}, headers=me).status_code == 422
    client.put(f"{url}/{ids['Тавіра']}/checks/exact", json={"result": "free", "classes": "25"}, headers=me)
    assert known()["name_exact_checked"] and not known()["name_similar_checked"]
    r = client.put(f"{url}/{ids['Тавіра']}/checks/similar", json={"result": "risk", "note": "Тавера, клас 25"}, headers=me).json()
    assert r["names"][0]["checks"]["similar"]["at"]
    assert known()["names_checked"] == 1
    # друга основна замінює першу
    r = client.patch(f"{url}/{ids['Корсо']}", json={"status": "main"}, headers=me).json()
    assert [x["status"] for x in r["names"]] == ["final", "main"]


def test_associations_and_choice(client, book):
    fill(client, book, "first", PLAT, step=3)
    put_sheet(client, book, "criteria", [{"name": "характер"}, {"name": "ріст"}])
    url, me = f"{book['book']}/names", book["first"]
    for n in ("Корсо", "Злива"):
        r = client.post(url, json={"name": n}, headers=me).json()
    a, b = (x["id"] for x in r["names"])
    for i, w in enumerate(["дощ, парасоля", "злість", "дощу", "вода"]):
        r = client.post(f"{url}/{b}/heard", json={"who": f"Л{i}", "words": w}, headers=me).json()
    m = next(x for x in r["names"] if x["id"] == b)
    assert r["intended"] == ["спокій", "дощ", "ремесло"] and (m["match"]["k"], m["match"]["n"]) == (2, 4)
    client.put(f"{url}/{a}/scores", json={"points": {"характер": 5, "ріст": 1}}, headers=me)
    r = client.put(f"{url}/{b}/scores", json={"points": {"характер": 2, "ріст": 3}}, headers=me).json()
    # доки оцінили не всі, переможця немає, а чужі бали не видно
    assert r["choice"] is None and next(x for x in r["names"] if x["id"] == a)["my_scores"] == {"характер": 5, "ріст": 1}
    for who in [k for k in ("second", "third") if k in book]:
        r = client.get(url, headers=book[who]).json()
        assert "scores" not in r["names"][0] and not next(x for x in r["names"] if x["id"] == a)["my_scores"]
        for n, points in ((a, {"характер": 4, "ріст": 2}), (b, {"характер": 2, "ріст": 3})):
            r = client.put(f"{url}/{n}/scores", json={"points": points}, headers=book[who]).json()
    assert r["choice"]["winner"] == "Корсо" and r["choice"]["shaky"]


def test_platform_replaces_the_draft_and_keeps_versions(client, book):
    make_platform(client, book)
    p = client.get(f"{book['book']}/platform", headers=book["first"]).json()
    assert p["versions"][0]["version"] == 1 and {"limit", "value", "tone", "no_words", "platform"} <= {r["kind"] for r in p["rules"]}
    with SessionLocal() as s:
        assert "Дощ більше не скасовує вечір." in get_context(s, book["id"]).brand_dna
    decide(client, book, "t3.1", n=3, statement="Вечір не залежить від погоди.")
    v = client.get(f"{book['book']}/platform", headers=book["first"]).json()["versions"]
    assert [x["version"] for x in v] == [2, 1] and "Дощ більше" in v[1]["text"]


def test_check_shows_excerpt_and_rule(client, book):
    r = client.post(f"{book['book']}/checks", json={"text": "Будь-який текст"}, headers=book["first"])
    assert r.status_code == 422
    make_platform(client, book)
    text = "Це розкішний дощовик. Сховай свої недоліки під ним. Доставка завтра."
    r = client.post(f"{book['book']}/checks", json={"text": text}, headers=book["first"]).json()
    assert {f["by"] for f in r["findings"]} == {"code", "model"}
    assert all(f["excerpt"] in text and f["rule"]["text"] for f in r["findings"])
    assert r["no_rule"] == ["доставка"]
    assert client.get(f"{book['book']}/checks", headers=book["guest"]).json()["checks"][0]["id"] == r["id"]
    assert client.post(f"{book['book']}/checks", json={"text": text}, headers=book["guest"]).status_code == 403


def test_book_has_no_empty_pages(client, book):
    empty = client.get(book["book"], headers=book["first"]).json()
    assert empty["pages"] == []
    assert [p["key"] for p in empty["ahead"]] == ["idea", "people", "platform", "name", "money", "collection", "batch", "launch", "lessons"]
    assert all(p["steps"] and p["about"] for p in empty["ahead"]), "зміст наперед каже, після якого кроку і про що"
    assert client.get(f"{book['book']}.docx", headers=book["first"]).status_code == 422
    make_platform(client, book)
    decide(client, book, "t3.2", n=3, statement="Для тих, хто ходить пішки щодня.")
    got = client.get(book["book"], headers=book["first"]).json()
    assert [p["key"] for p in got["pages"]] == ["idea", "platform"]
    assert not {"idea", "platform"} & {p["key"] for p in got["ahead"]}
    block = got["pages"][0]["blocks"][0]
    assert block["ground_label"] and block["version"] == 1 and block["by"] == "first"
    assert any(b["key"] == "circle" for b in got["pages"][1]["blocks"])
    r = client.get(f"{book['book']}.docx?page=platform", headers=book["first"])
    text = "\n".join(p.text for p in Document(io.BytesIO(r.content)).paragraphs)
    assert "Дощ більше не скасовує вечір." in text and "Підстава" in text


def test_private_answers_never_reach_the_book_or_chat(client, book):
    make_platform(client, book)
    client.put(f"{book['url']}/steps/1/answers/q1.m3", json={"text": "Таємниця про контракт"}, headers=book["first"])
    assert "Таємниця" not in client.get(book["book"], headers=book["first"]).text


def test_chat_answers_from_the_book(client, book):
    make_platform(client, book)
    r = client.post(f"/api/projects/{book['id']}/chat", json={"question": "Що ми вирішили про вечір?"}, headers=book["first"])
    assert r.status_code == 200, r.text
    c = r.json()["citations"][0]
    assert c["fragment_id"].startswith("book:") and c["source_type"] == "book" and c["verified"] and r.json()["respondents_for"] == 0


def test_portraits_doubts_and_facts(client, book):
    with SessionLocal() as s:
        quotes = [{"fragment": f"L{i}-1", "who": f"L{i}", "quote": "боюся, що не вгадаю розмір"} for i in range(3)]
        s.add(DraftRow(project_id=book["id"], kind="people", data={
            "portraits": [{"id": 1, "name": "Та, що ходить пішки", "situation": "Щодня.", "traits": [{"kind": "біль", "text": "капюшон закриває огляд", "quotes": quotes[:2], "guess": False}]}],
            "path": [], "doubts": [{"text": "не вгадаю розмір", "quotes": quotes}, {"text": "промокне", "quotes": quotes[:1]}]}))
        s.commit()
    url = f"{book['book']}/people"
    r = client.patch(f"{url}/1", json={"add": {"kind": "хто", "text": "любить театр"}}, headers=book["first"]).json()
    assert r["portraits"][0]["people"] == 2 and _facts(book["id"])["traits_without_quotes"] == 1
    client.patch(f"{url}/1", json={"guess": 1}, headers=book["first"])
    f = _facts(book["id"])
    assert (f["traits_without_quotes"], f["doubts_left"], f["doubt_top"], f["doubt_top_people"], f["doubt_people"]) == (0, 2, "не вгадаю розмір", 3, 3)
    put_sheet(client, book, "answers", [{"doubt": "Не вгадаю розмір", "answer": "Таблиця з мірками"}])
    assert _facts(book["id"])["doubt_top"] == "промокне"


def test_no_portrait_without_people(client, book):
    r = client.post(f"{book['book']}/people", headers=book["first"])
    assert r.status_code == 422 and "відповідей" in r.json()["detail"]


def _facts(pid):
    with SessionLocal() as s:
        return facts.gather(s, pid)




def test_names_from_lists_wait_for_own_list(client, book):
    """Зустріч почали без другого засновника: чужого списку він не бачить, доки не надішле свого."""
    fill(client, book, "first", {"q4.1": {"value": [{"name": "Корсо", "meaning": "Вулиця"}]}}, step=4)
    fill(client, book, "first", {"q3.1": "Чесність", "q3.2": "Бабуся", "q3.3": "Мокрий асфальт", "q3.4": "Перший.", "q3.5": "Дякуємо."}, step=3)
    assert client.post(f"{book['url']}/steps/4/meeting", headers=book["first"]).status_code == 200
    see = lambda who: client.get(f"{book['book']}/names", headers=book[who]).json()  # noqa: E731
    assert [x["name"] for x in see("first")["names"]] == ["Корсо"]
    for who in ("second", "guest"):
        assert see(who)["names"] == [] and see(who)["intended"] == [], who
    client.post(f"{book['book']}/names", json={"name": "Злива"}, headers=book["second"])
    assert [x["name"] for x in see("second")["names"]] == ["Злива"], "власну назву видно одразу"
    fill(client, book, "second", {"q4.1": {"value": [{"name": "Капюшон", "meaning": ""}]}}, step=4)
    assert "Корсо" in [x["name"] for x in see("second")["names"]]


PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def test_moodboard_pictures_reach_the_document(client, book):
    url = f"/api/projects/{book['id']}/collection/images"
    webp = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 40
    for name, data, kind, caption in (("a.png", PNG, "image/png", "Колір мокрого асфальту"), ("b.webp", webp, "image/webp", "Світло ліхтаря")):
        r = client.post(url, files={"file": (name, data, kind)}, data={"kind": "mood", "caption": caption}, headers=book["first"])
        assert r.status_code == 200, r.text
    got = client.get(book["book"], headers=book["guest"]).json()
    block = next(b for p in got["pages"] for b in p["blocks"] if b["key"] == "moodboard")
    assert [x["caption"] for x in block["images"]] == ["Колір мокрого асфальту", "Світло ліхтаря"] and "data" not in block["images"][0]
    r = client.get(f"{book['book']}.docx", headers=book["guest"])
    assert r.status_code == 200
    doc = Document(io.BytesIO(r.content))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert len(doc.inline_shapes) == 1 and "Колір мокрого асфальту" in text
    assert "Світло ліхтаря (зображення дивіться в Сонарі)" in text


def test_ground_in_the_book_shows_what_stands_behind(client, book):
    with SessionLocal() as s:
        quotes = [{"fragment": f"L{i}-1", "who": f"L{i}", "quote": "боюся, що не вгадаю розмір"} for i in range(3)]
        s.add(DraftRow(project_id=book["id"], kind="people", data={"portraits": [], "path": [], "doubts": [{"text": "не вгадаю розмір", "quotes": quotes}]}))
        s.commit()
    known = _facts(book["id"])
    assert known["doubt_people"] == 3
    steps = client.get(f"{book['url']}/steps/9", headers=book["first"]).json()
    topic = next(t["id"] for t in steps["topics"] if _slot(9, t["id"]) == "card")
    r = decide(client, book, topic, n=9, statement="Таблиця з мірками біля кожної речі").json()
    assert (r["ground"], r["refs"][0]["text"]) == ("people_said", "про сумніви сказали людей: 3")
    page = client.get(book["book"], headers=book["first"]).json()["pages"]
    assert "про сумніви сказали людей: 3" in str(page)


def _slot(n, topic_id):
    from app.modules.journey.infrastructure.templates import base_steps

    return next(x for x in base_steps() if x.n == n).topic(topic_id).slot
