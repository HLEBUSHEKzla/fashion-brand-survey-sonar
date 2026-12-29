"""Колекція через API: картки, нитка від потреби до речі, зразки, знімок продажів. Числа вказівок звіряємо з умовою."""
import io

import pytest
from docx import Document
from openpyxl import Workbook, load_workbook

from app.modules.collection.application import needs as thread
from app.modules.journey.application import facts, forecasts
from app.shared.db import SessionLocal
from tests.test_money import fill_all
from tests.test_path import decide, fill, team  # noqa: F401

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
SIGNALS = {"signals": [{"key": "a", "claim": "Капюшон закриває огляд", "title": "Огляд", "level": 3, "level_label": "підтверджено", "n_respondents": 12, "review": {}, "evidence": [{"quote": "нічого не бачу збоку", "respondent": "R1"}], "counter_evidence": []},
                       {"key": "b", "claim": "Плащ мнеться в сумці", "title": "Складання", "level": 2, "level_label": "ймовірно", "n_respondents": 6, "review": {}, "evidence": [], "counter_evidence": []},
                       {"key": "c", "claim": "Відхилений висновок", "title": "Відхилено", "level": 4, "level_label": "", "n_respondents": 30, "review": {"status": "rejected"}, "evidence": [], "counter_evidence": []}],
           "hypotheses": [{"text": "Люди мокнуть, бо капюшон заважає", "signal_keys": ["a"]}]}


@pytest.fixture
def col(team, monkeypatch):  # noqa: F811
    monkeypatch.setattr(thread, "signals", lambda s, pid: SIGNALS)
    return {**team, "col": f"/api/projects/{team['id']}/collection", "money": f"/api/projects/{team['id']}/money"}


def call(client, t, method, path, who="first", status=200, **kw):
    r = getattr(client, method)(t["col"] + path, headers=t[who], **kw)
    assert r.status_code == status, r.text
    return r.json() if r.headers["content-type"].startswith("application/json") else r


def make(client, t, name, role="base", card=None, **numbers):
    out = call(client, t, "post", "/items", json={"name": name, "role": role})
    i = out["items"][-1]["id"]
    if card or numbers:
        call(client, t, "patch", f"/items/{i}", json={"card": card or {}, "numbers": numbers})
    return i


def known(t):
    with SessionLocal() as s:
        return facts.gather(s, t["id"])


def plan(client, t, **numbers):
    """Числа бізнес-плану й рішення ②: з цієї миті є бюджет партії."""
    fill_all(client, t, **numbers)
    for who in ("first", "second"):
        client.post(f"{t['url']}/steps/5/topics/t5.10/opinion", json={"text": "Можна", "option": "go"}, headers=t[who])
    client.put(f"{t['url']}/sheets/agreements", json={"data": {"stop_limit": "нижче 80 000 грн"}}, headers=t["first"])
    assert decide(client, t, "t5.10", n=5, option="go", reason="Витримуємо").status_code == 200


def test_cards_check_what_is_written(client, col):
    i = make(client, col, "Дощовик")
    call(client, col, "post", "/items", json={"name": "дощовик"}, status=422)
    call(client, col, "post", "/items", json={"name": "Плащ", "role": "зірка"}, status=422)
    call(client, col, "post", "/items", json={"name": "Плащ"}, who="guest", status=403)
    for bad in ({"numbers": {"quantity": 2.5}}, {"numbers": {"cost": -1}}, {"numbers": {"price": "дорого"}}, {"card": {"mockup": "золото"}}):
        call(client, col, "patch", f"/items/{i}", json=bad, status=422)
    out = call(client, col, "patch", f"/items/{i}", json={"card": {"fit": "вільна", "material": "поліамід 90 г"}, "numbers": {"cost": "400", "price": "1 200", "sizes": {"S": 10, "M": "20"}}})
    assert out["items"][0]["markup"] == 3 and out["items"][0]["lacking"] == []
    f = known(col)
    assert f["items_count"] == 1 and f["specs_incomplete"] == 0 and f["materials_by_word"] == 1 and f["sizes_by_guess"] == 1 and f["our_items_share"] == 1


def test_dropped_item_stays_in_the_idea_bank(client, col):
    i = make(client, col, "Кепка")
    out = call(client, col, "put", f"/items/{i}/verdict", json={"verdict": "drop", "reason": "Не наша справа"})
    assert out["items"][0]["verdict"] == "drop" and known(col)["items_count"] == 0
    from app.modules.ideas.api import listing
    with SessionLocal() as s:
        assert any(x["title"] == "Кепка" and "Не наша справа" in x["description"] for x in listing(s, col["id"]))


def test_list_is_compared_with_the_budget(client, col):
    make(client, col, "Дощовик", cost=400, price=1200, quantity=100)
    assert known(col)["items_over_budget"] is None, "без плану бюджету немає"
    plan(client, col)
    limit = call(client, col, "get", "")["totals"]["budget"]
    assert limit == pytest.approx(200 * (400 * 1.05 / 0.96))
    make(client, col, "Пальто", "statement", cost=900, quantity=100)
    f = known(col)
    assert f["items_money"] == 130000 and f["items_over_budget"] == round(130000 - limit) and f["matrix_cut"] == "Пальто"
    make(client, col, "Без чисел")
    t = call(client, col, "get", "")["totals"]
    assert t["borrowed"] and t["unknown"] == ["Без чисел"]


def test_matrix_finds_sets_and_the_uncovered(client, col):
    a, b, c = (make(client, col, n, cost=400, quantity=q) for n, q in (("Дощовик", 100), ("Плащ", 80), ("Сумка", 60)))
    m = call(client, col, "get", "/needs")
    assert [n["title"] for n in m["needs"]] == ["Огляд", "Складання"] and m["needs"][0]["weight"] == 75
    assert m["for_nobody"] == ["Дощовик", "Плащ", "Сумка"] and m["sets"] == [] and "бюджет" in m["no_sets"]
    plan(client, col)
    for item, need, strength in ((a, 0, 9), (b, 1, 3)):
        m = call(client, col, "put", "/needs", json={"item_id": item, "need": SIGNALS["signals"][need]["claim"], "strength": strength})
    assert m["sets"][0]["items"] == ["Дощовик", "Плащ"] and m["sets"][0]["uncovered"] == [] and m["for_nobody"] == ["Сумка"]
    call(client, col, "put", "/needs", json={"item_id": a, "need": "Відхилений висновок", "strength": 9}, status=404)
    call(client, col, "put", "/needs", json={"item_id": a, "need": "Плащ мнеться в сумці", "strength": 5}, status=422)
    f = known(col)
    assert f["our_items_share"] == pytest.approx(1 / 3) and f["our_items_money"] == 24000 and f["matrix_cut"] == "Сумка", "спершу радимо зняти те, що не з потреб"
    w = call(client, col, "get", f"/items/{a}/why")
    chain = {x["name"]: x for x in w["chain"]}
    assert w["from_people"] and chain["Припущення"]["text"].startswith("Люди мокнуть") and chain["Потреба"]["quotes"][0]["who"] == "R1" and chain["Цінність"]["missing"]
    assert not call(client, col, "get", f"/items/{c}/why")["from_people"]


def test_threshold_comes_before_the_result(client, col):
    i = make(client, col, "Дощовик")
    rows = call(client, col, "post", f"/items/{i}/tests", json={"name": "вода", "must": True})
    t = rows[0]["tests"][0]["id"]
    call(client, col, "put", f"/tests/{t}/result", json={"result": "сухо", "passed": True}, status=422)
    assert known(col)["tests_without_threshold"] == 1
    call(client, col, "put", f"/tests/{t}/threshold", json={"threshold": "сухо 30 хвилин"})
    call(client, col, "put", f"/tests/{t}/result", json={"result": "промок за 20", "passed": False})
    f = known(col)
    assert f["must_tests_open"] == 1 and f["must_tests_names"] == "Дощовик: вода" and f["thresholds_changed"] == 0
    call(client, col, "put", f"/tests/{t}/threshold", json={"threshold": "сухо 15 хвилин"}, status=422)
    call(client, col, "put", f"/tests/{t}/threshold", json={"threshold": "сухо 15 хвилин", "why": "для міста досить"})
    f = known(col)
    assert f["thresholds_changed"] == 1 and "Дощовик: вода" in f["thresholds_changed_names"]
    usual = call(client, col, "post", f"/items/{i}/tests/usual")[0]["tests"]
    again = call(client, col, "post", f"/items/{i}/tests/usual")[0]["tests"]
    assert len(usual) == len(again) > 1


def test_likes_signups_and_money_are_different(client, col):
    i, j = make(client, col, "Сукня"), make(client, col, "Проба", "trial")
    call(client, col, "put", f"/items/{i}/demand", json={"seen": 10, "orders": 20}, status=422)
    call(client, col, "put", f"/items/{i}/demand", json={"how": "photo", "seen": 60, "likes": 40, "signups": 9})
    f = known(col)
    assert f["demand_only_clicks_names"] == "Сукня" and f["judged_by_photo"] == 1 and f["likes_no_orders"] == 0 and f["demand_few"] == 0, "нуль замовлень і «не питали» — різні речі"
    call(client, col, "put", f"/items/{i}/demand", json={"how": "real", "seen": 60, "likes": 40, "orders": 0})
    f = known(col)
    assert f["likes_no_orders"] == 1 and f["demand_only_clicks"] == 0 and f["judged_by_photo"] == 0 and (f["demand_few_did"], f["demand_few_seen"], f["demand_needed"]) == (0, 60, 391)
    # поріг, записаний після показу, не робить тест пройденим
    call(client, col, "put", f"/items/{i}/demand", json={"seen": 60, "orders": 30, "p0": 0.02, "p1": 0.5})
    assert call(client, col, "get", "/samples")["samples"][0]["demand_result"]["outcome"] == "few"
    call(client, col, "put", f"/items/{j}/demand", json={"p0": 0.02, "p1": 0.5})
    call(client, col, "put", f"/items/{j}/demand", json={"p0": 0.02, "p1": 0.5, "seen": 60, "orders": 40, "how": "real"})
    assert call(client, col, "get", "/samples")["samples"][1]["demand_result"]["outcome"] == "passed" and known(col)["trial_beats_base"]


def test_rounds_wearing_and_quantity(client, col):
    i = make(client, col, "Дощовик", cost=400, price=1200, quantity=50)
    for k in range(4):
        call(client, col, "post", f"/items/{i}/rounds", json={"what": f"коло {k}", "spent": 1000})
    call(client, col, "post", f"/items/{i}/worn", json={"who": "сестра", "audience": "own", "days": 3})
    f = known(col)
    assert f["many_rounds"] == 1 and f["dev_per_unit"] == 80 and f["worn_only_own_names"] == "Дощовик" and f["worn_count"] == 1
    call(client, col, "post", f"/items/{i}/worn", json={"audience": "strangers", "days": 5})
    assert known(col)["worn_only_own"] == 0
    call(client, col, "delete", f"/items/{i}/worn/7", status=404)
    call(client, col, "get", f"/items/{i}/quantity?expect=100&spread=30", status=409)
    plan(client, col)
    q = call(client, col, "get", f"/items/{i}/quantity?expect=100&spread=30")
    assert 100 < q["units"] < 130 and q["lose_short"] > q["lose_extra"] == 400
    assert known(col)["half_sold_result"] == round(25 * 1200 * 0.77 - 50 * 400)


def test_images_are_checked_by_content(client, col):
    post = lambda data, **form: client.post(f"{col['col']}/images", files={"file": ("a.png", data, "image/png")}, data=form, headers=col["first"])  # noqa: E731
    assert post(b"<svg onload=alert(1)>").status_code == 422 and post(b"\xff\xd8\xff" + b"0" * (4 * 1024 * 1024 + 1)).status_code == 422
    for k in range(3):
        b = post(PNG, source="Бренд А", caption="лінія плеча" if k == 0 else "").json()
    f = known(col)
    assert f["images_without_caption"] == 2 and f["same_brand_refs"] == 3 and f["same_brand_name"] == "Бренд А"
    one = b["images"][0]["id"]
    r = call(client, col, "get", f"/images/{one}")
    assert r.content == PNG and r.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/projects/{col['id'] + 1000}/collection/images/{one}", headers=col["first"]).status_code in (403, 404)
    call(client, col, "patch", f"/images/{one}", json={"archived": True})
    assert known(col)["same_brand_refs"] == 2


def test_combinations_are_repeatable(client, col):
    assert call(client, col, "get", "/combos")["empty"] == ["матеріали", "речі", "теми"]
    client.put(f"{col['url']}/sheets/boxes", json={"data": {"material": "льон, джинс", "item": "жилет, плащ", "theme": "море, цирк"}}, headers=col["first"])
    a, b = (call(client, col, "get", "/combos?seed=7") for _ in range(2))
    assert a["mix"] == b["mix"] and set(a["mix"]) == {"material", "item", "theme"} and a["total"] == 8


SALES = "Позиція;Продано;Залишок;Тижнів;Ціна;Телефон клієнта\nДощовик M;40;0;4;1200;+380000000000\nПлащ;6;54;4;1500;\nСумка;зламано;1;4;300;\n"


def sell(client, t, text=SALES, **form):
    r = client.post(f"{t['col']}/sales", files={"file": ("sales.csv", text.encode("cp1251"), "text/csv")}, data=form, headers=t["first"])
    return r


def test_sales_table_without_people(client, col):
    a, b = make(client, col, "Дощовик"), make(client, col, "Плащ", "trial")
    v = sell(client, col, season_weeks="12", buyers="30", repeat="2", asked_for="Питали дитячі", day="2026-05-01").json()
    assert v["import"] == {"rows": 2, "skipped": 1, "dropped_columns": ["Телефон клієнта"], "unknown": [], "settled": 0} and "380000" not in str(v)
    p = {x["name"]: x for x in v["positions"]}
    assert p["Дощовик M"]["item_id"] == a and p["Дощовик M"]["sold_out"] and p["Дощовик M"]["demand"] == 120 and p["Плащ"]["weeks_left"] == 36
    f = known(col)
    assert (f["sales_positions"], f["sold_out"], f["sold_out_demand"], f["buyers"]) == (2, 1, 120, 30) and f["repeat_share"] == pytest.approx(1 / 15) and not f["trial_outsold_base"]
    client.put(f"{col['url']}/sheets/weak_rule", json={"data": {"share": 30, "season": "до серпня"}}, headers=col["first"])
    call(client, col, "patch", f"/items/{b}", json={"after": "keep"})
    assert known(col)["weak_kept_names"] == "Плащ"
    assert sell(client, col, "Дата;Сума\n1;2\n").status_code == 422 and sell(client, col, day="учора").status_code == 422 and sell(client, col, buyers="2", repeat="5").status_code == 422


def test_batch_decision_is_a_forecast_that_gets_checked(client, col):
    a, b = make(client, col, "Дощовик", cost=400, quantity=40), make(client, col, "Плащ", "trial", cost=500, quantity=60)
    for i in (a, b):
        call(client, col, "put", f"/items/{i}/verdict", json={"verdict": "batch"})
    for who, votes in (("first", {str(a): {"vote": "yes", "why": ""}, str(b): {"vote": "no", "why": "дорого"}}), ("second", {str(a): {"vote": "yes", "why": ""}, str(b): {"vote": "yes", "why": "гарний"}})):
        fill(client, col, who, {"q8.1": {"value": votes}}, step=8, send=False)
        client.post(f"{col['url']}/steps/8/answers/send", headers=col[who])
    f = known(col)
    assert f["votes_split"] == 1 and f["votes_split_names"] == "Плащ" and f["small_batch_note"]
    for who in ("first", "second"):
        client.post(f"{col['url']}/steps/8/topics/t8.5/opinion", json={"text": "Замовляємо", "option": "order"}, headers=col[who])
    r = decide(client, col, "t8.5", n=8, option="order", reason="Числа сходяться")
    assert r.status_code == 200, r.text
    with SessionLocal() as s:
        mine = {x["about"]: x for x in forecasts.listing(s, col["id"]) if (x["about"] or "").startswith("item:")}
    assert set(mine) == {f"item:{a}", f"item:{b}"} and mine[f"item:{a}"]["probability"] > mine[f"item:{b}"]["probability"]
    assert sell(client, col, season_weeks="12").json()["import"]["settled"] == 1, "розпродане справдилося, а для іншого сезон ще триває"
    assert sell(client, col, season_weeks="4").json()["import"]["settled"] >= 1
    with SessionLocal() as s:
        done = {x["about"]: x["came_true"] for x in forecasts.listing(s, col["id"]) if x["about"]}
    assert done[f"item:{a}"] is True and done[f"item:{b}"] is False


def test_files_for_the_maker(client, col):
    call(client, col, "get", "/spec.docx", status=422)
    make(client, col, "=Дощовик", card={"fit": "вільна"}, cost=400, price=1200, quantity=30, sizes={"S": 10, "M": 20})
    make(client, col, "Плащ", cost=500, quantity=10, sizes={"S": 1})
    text = Document(io.BytesIO(call(client, col, "get", "/spec.docx").content))
    assert any("Бракує: матеріал" in p.text for p in text.paragraphs) and any("Запитання до виробника" in p.text for p in text.paragraphs)
    ws = load_workbook(io.BytesIO(call(client, col, "get", "/matrix.xlsx").content)).active
    head = [c.value for c in ws[1]]
    col_q = head.index("Кількість")
    assert ws["A2"].value == "'=Дощовик" and str(ws.cell(2, col_q + 1).value).startswith("=SUM(") and ws.cell(3, col_q + 1).value == 10, "сума розмірів не збігається — лишаємо вказану кількість"


def test_xlsx_sales_and_excel_numbers(client, col):
    wb = Workbook()
    for row in (["Товар", "Продано", "Залишок"], ["Плащ", 3, 7]):
        wb.active.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post(f"{col['col']}/sales", files={"file": ("s.xlsx", buf.getvalue())}, headers=col["first"])
    assert r.status_code == 200 and r.json()["positions"][0]["share"] == 0.3
