"""Гроші через API: числа, версії, вказівки, бізнес-план і xlsx, який рахує те саме."""
import io
import re

import pytest
from docx import Document
from openpyxl import load_workbook

from app.modules.journey.application import facts, forecasts
from app.shared.db import SessionLocal
from tests.test_path import decide, team  # noqa: F401

NUMBERS = {"material": 250, "work": 120, "packaging": 30, "defects": 4, "inflation": 5, "price": 1200, "tax": 5, "acquiring": 2, "ads": 16, "batch": 200, "samples": 20000,
           "shoot": 30000, "trademark": 10000, "fixed": 25000, "own": 400000, "sales": 90, "payout": 5000}


@pytest.fixture
def money(team):  # noqa: F811
    return {**team, "money": f"/api/projects/{team['id']}/money"}


def put(client, t, key, value, **more):
    r = client.put(f"{t['money']}/numbers/{key}", json={"value": value, "precision": "offer", **more}, headers=t["first"])
    assert r.status_code == 200, r.text
    return r.json()


def fill_all(client, t, **other):
    for k, v in {**NUMBERS, **other}.items():
        out = put(client, t, k, v)
    return out


def known(t):
    with SessionLocal() as s:
        return facts.gather(s, t["id"])


def test_nothing_is_counted_too_early(client, money):
    v = client.get(money["money"], headers=money["first"]).json()
    assert v["result"] is None and v["next"] == "material" and v["total"] == 17
    assert known(money)["finance_ready"] is False
    assert client.get(f"{money['money']}/model.xlsx", headers=money["first"]).status_code == 422
    assert client.get(f"{money['money']}/try?price=900", headers=money["first"]).status_code == 409


def test_bad_numbers_are_refused(client, money):
    for key, body in (("material", {"value": -5}), ("material", {"value": "дорого"}), ("defects", {"value": 100}), ("sales", {"value": 90, "bad": 100, "good": 200}), ("material", {"value": 1, "precision": "мабуть"})):
        assert client.put(f"{money['money']}/numbers/{key}", json=body, headers=money["first"]).status_code == 422, (key, body)
    assert client.put(f"{money['money']}/numbers/nothing", json={"value": 1}, headers=money["first"]).status_code == 404
    assert client.put(f"{money['money']}/numbers/material", json={"value": 1}, headers=money["guest"]).status_code == 403
    assert put(client, money, "own", "400 000,50")["numbers"]["own"]["value"] == 400000.5


def test_facts_for_hints(client, money):
    fill_all(client, money, tax=0, ads=None)
    f = known(money)
    assert f["finance_ready"] and f["missing_costs"] == "податок, реклама" and f["cost_guess"] is False
    put(client, money, "tax", 0, source="єдиний податок фіксований, він у щомісячних")
    assert known(money)["missing_costs"] == "реклама"
    put(client, money, "own", 90000)
    f = known(money)
    assert f["slow_deepest"] < 0 and f["slow_negative_month"] == 1 and f["slow_gap"] == -f["slow_deepest"] and f["reserve_months"] == 0
    client.put(f"{money['money']}/channels", json={"channels": [{"name": "сайт", "share": 60}, {"name": "майданчик", "share": 40, "commission": 55, "delivery": 90}]}, headers=money["first"])
    assert known(money)["losing_channels"] == "майданчик" and known(money)["losing_left"] < 0
    put(client, money, "discount", 20)
    assert known(money)["discount_times"] > 1


def test_the_agreed_version_stays(client, money):
    fill_all(client, money)
    client.post(f"{money['url']}/steps/5/topics/t5.10/opinion", json={"text": "Можна починати", "option": "go"}, headers=money["first"])
    client.post(f"{money['url']}/steps/5/topics/t5.10/opinion", json={"text": "Згоден, але обережно", "option": "go"}, headers=money["second"])
    client.put(f"{money['url']}/sheets/agreements", json={"data": {"stop_limit": "залишок нижче 80 000 грн"}}, headers=money["first"])
    r = decide(client, money, "t5.10", n=5, option="go", reason="Повільний сценарій витримуємо")
    assert r.status_code == 200, r.text
    v = put(client, money, "material", 310)
    assert v["version"] == 2 and [h["version"] for h in v["history"]] == [2, 1] and v["history"][0]["cost"] > v["history"][1]["cost"]


def test_changed_cost_marks_later_decisions(client, money):
    fill_all(client, money)
    decide(client, money, "t5.5", n=5, statement="Від 55 речей на місяць")
    put(client, money, "work", 200)
    d = client.get(f"{money['url']}/steps/5", headers=money["first"]).json()["decisions"]
    stale = next(x for x in d if x["slot"] == "break_even")["stale"]
    assert stale and "собівартість була" in stale[0]["because"]


def test_three_estimates_give_a_chance(client, money):
    fill_all(client, money, own=200000)
    assert client.get(money["money"], headers=money["first"]).json()["chances"] is None
    v = put(client, money, "sales", 90, bad=20, good=130)
    assert 0 < v["chances"]["out_of_money"] <= 1 and v["chances"]["numbers"] == ["Продажі за місяць"] and v["chances"]["runs"] == 5000


def test_plan_shows_what_is_missing(client, money):
    fill_all(client, money)
    decide(client, money, "t1.2", statement="Дощовики, у яких не соромно на побачення.")
    p = client.get(f"{money['money']}/plan", headers=money["first"]).json()
    assert [x["title"] for x in p["sections"]] == ["Резюме", "Бізнес", "Продукт", "Ринок", "Маркетинг", "Операції", "Фінанси"]
    assert p["sections"][0]["parts"][0]["text"].startswith("Дощовики") and any(x["step"] == 3 for x in p["sections"][0]["lacking"])
    assert p["speech"]["words"] > 10 and not p["speech"]["too_long"]
    text = "\n".join(x.text for x in Document(io.BytesIO(client.get(f"{money['money']}/plan.docx", headers=money["first"]).content)).paragraphs)
    assert "Ще не вирішено" in text and "Підстава" in text
    client.put(f"{money['url']}/sheets/grant", json={"data": {"problem": "Дощовиків, у яких видно, не шиють."}}, headers=money["first"])
    g = client.get(f"{money['money']}/grant", headers=money["first"]).json()
    sides = {x["title"]: x["items"] for x in p["sides"]}
    assert any("повільніші" in x for x in sides["Сильне"]) and any("10%" in x for x in sides["Загрози"]) and "Можливості" not in sides, "порожнього боку не показуємо"
    assert g[0]["parts"][0]["source"] == "ви написали для заявки" and g[1]["parts"] == [] and g[4]["parts"][0]["source"] == "розрахунок"
    assert client.get(f"{money['money']}/grant.docx", headers=money["first"]).status_code == 200


class Sheets:
    """Рахує формули файла, як це зробив би Excel. Вистачає для арифметики, IF, MIN, SUM, SUMPRODUCT і ROUNDUP."""

    def __init__(self, data: bytes):
        self.wb, self.done = load_workbook(io.BytesIO(data)), {}

    def cell(self, sheet: str, ref: str):
        key = (sheet, ref.replace("$", ""))
        if key not in self.done:
            v = self.wb[sheet][key[1]].value
            self.done[key] = self.run(sheet, v[1:]) if isinstance(v, str) and v.startswith("=") else v
        return self.done[key]

    def area(self, sheet: str, a: str, b: str):
        return [self.cell(sheet, c.coordinate) for row in self.wb[sheet][f"{a}:{b}".replace("$", "")] for c in row]

    def run(self, sheet: str, f: str):
        import math
        texts = []
        f = re.sub(r'"[^"]*"', lambda m: texts.append(m.group(0)) or f"T[{len(texts) - 1}]", f)
        refs = []
        f = re.sub(r"(?:'([^']+)'!)?(\$?[A-Z]\$?\d+):(\$?[A-Z]\$?\d+)", lambda m: refs.append(("a", m.group(1) or sheet, m.group(2), m.group(3))) or f"R({len(refs) - 1})", f)
        f = re.sub(r"(?:'([^']+)'!)?(\$?[A-Z]\$?\d+)(?!\d)", lambda m: refs.append(("c", m.group(1) or sheet, m.group(2))) or f"R({len(refs) - 1})", f)
        # IF має рахувати лише потрібну гілку: інакше ділення на нуль спрацює дарма
        get = lambda i: self.area(*refs[i][1:]) if refs[i][0] == "a" else self.cell(*refs[i][1:])  # noqa: E731
        env = {"R": get, "T": [t.strip('"') for t in texts], "MIN": lambda *x: min(y for z in x for y in (z if isinstance(z, list) else [z])), "SUM": lambda x: sum(x),
               "SUMPRODUCT": lambda a, b: sum(p * q for p, q in zip(a, b)), "ROUNDUP": lambda x, n: math.ceil(round(x, 9)), "IF": lambda c, a, b: a if c else b}
        f = re.sub(r"(?<![<>=])=(?!=)", "==", f)
        return eval(f, {"__builtins__": {}}, env)  # noqa: S307 — власний файл із тесту


def test_xlsx_counts_the_same(client, money):
    fill_all(client, money, sales=70)
    client.put(f"{money['money']}/channels", json={"channels": [{"name": "сайт", "share": 60, "delivery": 15}, {"name": "=майданчик", "share": 40, "commission": 25, "cod": 10}]}, headers=money["first"])
    v = client.get(money["money"], headers=money["first"]).json()["result"]
    x = Sheets(client.get(f"{money['money']}/model.xlsx", headers=money["first"]).content)
    assert x.cell("Одна річ", "B2") == pytest.approx(v["cost"]) and x.cell("Одна річ", "B6") == pytest.approx(v["left"])
    assert x.cell("Старт і нуль", "B4") == pytest.approx(v["need_with_reserve"]) and x.cell("Старт і нуль", "B5") == v["break_even"]["units"]
    for key, sheet in zip(("slow", "plan", "fast"), x.wb.sheetnames[3:]):
        assert [x.cell(sheet, f"G{i}") for i in range(4, 16)] == pytest.approx([r["balance"] for r in v["scenarios"][key]["rows"]]), sheet
        assert x.cell(sheet, "B17") == pytest.approx(v["scenarios"][key]["lowest"])
    assert x.wb["Одна річ"]["A9"].value == "'=майданчик"


def agree(client, t, option="go"):
    for who in ("first", "second"):
        client.post(f"{t['url']}/steps/5/topics/t5.10/opinion", json={"text": "Можна", "option": option}, headers=t[who])
    client.put(f"{t['url']}/sheets/agreements", json={"data": {"stop_limit": "залишок нижче 80 000 грн"}}, headers=t["first"])
    r = decide(client, t, "t5.10", n=5, option=option, reason="Числа такі")
    assert r.status_code == 200, r.text


def promised(t):
    with SessionLocal() as s:
        return {f["about"]: f for f in forecasts.listing(s, t["id"]) if f["step"] == 5}


def test_money_decision_becomes_forecasts(client, money):
    fill_all(client, money)
    agree(client, money)
    f = promised(money)
    assert set(f) == {"money:sales", "money:zero"} and "90 шт." in f["money:sales"]["statement"] and f["money:sales"]["probability"] == 0.5, "без трьох оцінок шансу не вигадуємо"
    put(client, money, "sales", 90, bad=20, good=130)
    agree(client, money)
    f = promised(money)
    assert len(f) == 2 and f["money:sales"]["probability"] == pytest.approx(1 - 70 ** 2 / (110 * 70)) and f["money:zero"]["probability"] > f["money:sales"]["probability"]


def test_stopping_is_not_a_forecast(client, money):
    fill_all(client, money)
    agree(client, money, "stop")
    assert promised(money) == {}


def test_discount_and_own_markup_can_be_entered(client, money):
    fill_all(client, money)
    v = put(client, money, "discount", 20)
    assert set(v["later"]) == {"discount", "target_markup"} and v["discount"]["discount"] == 0.2 and v["discount"]["times"] > 1 and known(money)["discount_times"] > 1
    v = put(client, money, "target_markup", 2.5)
    assert v["result"]["markup"]["target"] == 2.5 and known(money)["markup_target"] == 2.5
    assert client.put(f"{money['money']}/numbers/discount", json={"value": 100}, headers=money["first"]).status_code == 422


def test_real_cost_changes_the_plan(client, money):
    fill_all(client, money)
    agree(client, money)
    col = f"/api/projects/{money['id']}/collection"
    ids = []
    for name, numbers in (("Дощовик", {"cost": 440, "price": 1200, "quantity": 150}), ("Плащ", {"cost": 500, "price": 1500, "quantity": 50})):
        ids.append(client.post(f"{col}/items", json={"name": name}, headers=money["first"]).json()["items"][-1]["id"])
        client.patch(f"{col}/items/{ids[-1]}", json={"numbers": numbers}, headers=money["first"])
    assert client.get(money["money"], headers=money["first"]).json()["again"] is None, "без зразків перераховувати нічого"
    client.patch(f"{col}/items/{ids[0]}", json={"numbers": {"cost_real": 520}}, headers=money["first"])
    v = client.get(money["money"], headers=money["first"]).json()
    rows = {r["key"]: r for r in v["again"]["rows"]}
    assert (v["again"]["items"], v["again"]["of"]) == (1, 2)
    assert rows["cost"]["was"] == pytest.approx(437.5) and rows["cost"]["now"] == pytest.approx((520 * 150 + 500 * 50) / 200) and rows["price"]["now"] == 1275
    assert v["result"]["cost"] == pytest.approx(437.5), "план лишається планом"
    p = client.get(f"{money['money']}/plan", headers=money["first"]).json()
    told = {x["title"]: x.get("text") for x in p["sections"][-1]["parts"]}
    assert told["Скільки коштує річ"].startswith("515") and "1 з 2" in told["Звідки собівартість"]
