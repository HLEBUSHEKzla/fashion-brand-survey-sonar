"""Зразки: тести з порогом, записаним до результату, і попит, де вподобання, запис і гроші рахуються окремо."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.collection.application.items import best_cost, find, items_of, test_ideas
from app.modules.collection.infrastructure.models import ItemRow, ItemTestRow
from app.modules.finance.api import agreed_plan, solved
from app.modules.journey.api import mark_changed, participants, sheet, values_of, votes
from app.modules.methods.api import check_price_limit, demand_test_size, test_outcome
from app.shared.db import utcnow

HOW = {"photo": "бачили на фото", "real": "тримали в руках", "pair": "обирали з двох справжніх"}
SAW = {"seen": "Побачили", "likes": "Вподобали", "signups": "Записалися", "orders": "Замовили або заплатили"}
OUTCOMES = {"passed": "поріг пройдено", "failed": "не пройдено", "between": "між порогом і успіхом", "few": "даних замало"}


def tests_of(s: Session, project_id: int, item_id: int | None = None) -> list[ItemTestRow]:
    q = select(ItemTestRow).where(ItemTestRow.project_id == project_id).order_by(ItemTestRow.id)
    return list(s.scalars(q.where(ItemTestRow.item_id == item_id) if item_id else q))


def _find(s: Session, project_id: int, test_id: int) -> ItemTestRow:
    row = s.get(ItemTestRow, test_id)
    if row is None or row.project_id != project_id:
        raise KeyError(test_id)
    return row


def add_test(s: Session, project_id: int, item_id: int, name: str, threshold: str = "", must: bool = False) -> ItemTestRow:
    find(s, project_id, item_id)
    if not name.strip():
        raise ValueError("Напишіть, що перевіряємо")
    if any(t.name.lower() == name.strip().lower() for t in tests_of(s, project_id, item_id)):
        raise ValueError("Такий тест для цієї речі вже є")
    row = ItemTestRow(project_id=project_id, item_id=item_id, name=name.strip()[:160], must=must, threshold=threshold.strip(), threshold_at=utcnow() if threshold.strip() else None,
                      result="", passed=None, result_at=None, changed={})
    s.add(row)
    s.commit()
    return row


def add_usual(s: Session, project_id: int, item_id: int) -> int:
    """Звичні для категорії тести одним натисканням. Пороги — орієнтир, їх варто перечитати."""
    known = {t.name.lower() for t in tests_of(s, project_id, item_id)}
    new = [t for t in test_ideas(s, project_id) if t["name"].lower() not in known]
    for t in new:
        add_test(s, project_id, item_id, t["name"], t["threshold"], t["must"])
    return len(new)


def set_threshold(s: Session, project_id: int, test_id: int, threshold: str, must: bool | None = None, why: str = "") -> ItemTestRow:
    t = _find(s, project_id, test_id)
    text = threshold.strip()
    if text != t.threshold:
        if t.result_at:
            if len(why.strip()) < 3:
                raise ValueError("Результат уже є. Напишіть, чому змінюєте поріг")
            t.changed = {"was": t.threshold, "why": why.strip(), "at": utcnow().date().isoformat()}
        t.threshold, t.threshold_at = text, utcnow() if text else None
    if must is not None:
        t.must = must
    s.commit()
    return t


def set_result(s: Session, project_id: int, test_id: int, result: str, passed: bool | None) -> ItemTestRow:
    t = _find(s, project_id, test_id)
    if passed is not None and not t.threshold:
        raise ValueError("Спершу запишіть поріг: без нього будь-який результат здасться добрим")
    if passed is not None and not result.strip():
        raise ValueError("Запишіть, що побачили")
    t.result, t.passed, t.result_at = result.strip(), passed, utcnow() if passed is not None else None
    s.commit()
    mark_changed(s, project_id, "test", f"новий результат тесту «{t.name}»")
    return t


def remove_test(s: Session, project_id: int, test_id: int) -> None:
    s.delete(_find(s, project_id, test_id))
    s.commit()


def save_demand(s: Session, project_id: int, item_id: int, body: dict) -> ItemRow:
    """Поріг пишуть до показу. Незаповнене лишається «не міряли», а не нулем."""
    i = find(s, project_id, item_id)
    if body.get("how") and body["how"] not in HOW:
        raise ValueError("Як показували: на фото, у руках або вибір із двох")
    d = {"shown": str(body.get("shown") or "").strip()[:500], "how": body.get("how") or ""}
    for k, title in SAW.items():
        v = body.get(k)
        if v not in (None, ""):
            if int(v) < 0:
                raise ValueError(f"«{title}»: число не може бути від'ємним")
            d[k] = int(v)
    if any(d.get(k, 0) > d.get("seen", 0) for k in ("likes", "signups", "orders")):
        raise ValueError("Зробити щось могли лише ті, хто побачив")
    for k in ("p0", "p1"):
        v = body.get(k)
        if v not in (None, ""):
            if not 0 < float(v) < 1:
                raise ValueError("Поріг — частка між 0 і 1")
            d[k] = float(v)
    if d.get("p1") and d["p1"] <= d.get("p0", 0):
        raise ValueError("Успіх має бути вищим за поріг")
    had = i.demand or {}
    if d.get("p0"):
        same = had.get("p0") == d["p0"] and had.get("p1") == d.get("p1")
        # час запису порога не змінюємо; якщо поріг переписали після показу, це видно
        d["p_at"] = had["p_at"] if same and had.get("p_at") else utcnow().date().isoformat()
        if had.get("p0") and not same and had.get("seen"):
            d["changed"] = {"was": [had["p0"], had.get("p1")], "at": utcnow().date().isoformat()}
        elif had.get("changed"):
            d["changed"] = had["changed"]
        d["late"] = bool(had.get("late")) if same else bool(had.get("seen") and not had.get("p0"))
    i.demand = d
    s.commit()
    mark_changed(s, project_id, "test", f"новий результат попиту на «{i.name}»")
    return i


def people_needed(d: dict) -> int:
    """Скільки людей має побачити річ. Якщо межу успіху не записано, беремо вдвічі вищу за поріг."""
    p0 = d.get("p0") or 0.02
    return demand_test_size(p0, d.get("p1") or min(max(0.04, 2 * p0), (1 + p0) / 2))


def demand_result(i: ItemRow) -> dict | None:
    """Рахує лише замовлення. Поріг, дописаний після показу, нічого не доводить."""
    d = i.demand or {}
    if not d.get("seen"):
        return None
    p0, p1 = (None, None) if d.get("late") or d.get("changed") else (d.get("p0"), d.get("p1"))
    need = people_needed(d)  # без розрахованої кількості людей одна покупка з одного показу здалася б успіхом
    r = test_outcome(d.get("orders", 0), d["seen"], p0, p1, need)
    return {**r, "label": OUTCOMES[r["outcome"]], "need": need, "rate": d.get("orders", 0) / d["seen"], "measured": "orders" in d}


def small_batch(s: Session, project_id: int, i: ItemRow) -> str:
    """Чим найменша партія дорожча і наскільки менший ризик. Береться з пропозицій виробників."""
    offers = sorted((m["min_batch"], m["price"]) for m in sheet(s, project_id, "makers") if m.get("min_batch") and m.get("price"))
    qty, cost = i.numbers.get("quantity"), best_cost(i)
    if len(offers) > 1 and qty and offers[0][0] < qty:
        big = min((p for b, p in offers if b <= qty), default=offers[-1][1])
        extra, less = offers[0][1] - big, qty * (cost or big) - offers[0][0] * ((cost or big) + offers[0][1] - big)
        if extra > 0 and less > 0:
            return f"Вона дорожча на {extra:.0f} грн за штуку, але ризик менший на {less:.0f} грн."
    return "За штуку вона зазвичай дорожча, зате ризикуєте меншим. Запитайте у виробника обидві ціни."


def may_see_votes(s: Session, project_id: int, user_id: int | None) -> bool:
    """Чужі голоси відкриваються після власного. Хто не голосує, той ні на що не вплине."""
    if user_id is None or user_id not in {p["user_id"] for p in participants(s, project_id)}:
        return True
    return any(x["user_id"] == user_id for x in values_of(s, project_id, "q8.1", private=True))


def samples(s: Session, project_id: int, user_id: int | None = None) -> list[dict]:
    """Усе, що відомо про кожен зразок, перед рішенням про нього."""
    ballots, plan, open_ = votes(s, project_id), agreed_plan(s, project_id), may_see_votes(s, project_id, user_id)
    hidden, ballots = bool(ballots) and not open_, ballots if open_ else {}
    got = solved(plan) if plan else None
    out = []
    for i in items_of(s, project_id):
        ts, v, cost, qty = tests_of(s, project_id, i.id), ballots.get(str(i.id)), best_cost(i), i.numbers.get("quantity")
        said = (v["yes"] + v["no"]) if v else 0
        spare = None
        if said and cost and qty and got:
            net = got["net"] * (i.numbers["price"] / got["price"] if i.numbers.get("price") else 1)
            # скільки щонайбільше варто витратити на ще одну перевірку, якщо вірити голосам
            spare = check_price_limit(v["yes"] / said, max(0.0, (net - cost) * qty), cost * qty) or None
        out.append({"id": i.id, "tests": [test_out(t) for t in ts], "demand_result": demand_result(i), "people_needed": people_needed(i.demand or {}), "votes": {"yes": v["yes"], "no": v["no"], "why": v["why"]} if v else None, "votes_hidden": hidden,
                    "small_batch": small_batch(s, project_id, i) if v and v["yes"] and v["no"] else None, "spent": sum(r["spent"] for r in i.rounds), "check_worth": spare,
                    "worn_strangers": sum(w["audience"] == "strangers" for w in i.worn)})
    return out


def test_out(t: ItemTestRow) -> dict:
    return {"id": t.id, "item_id": t.item_id, "name": t.name, "must": t.must, "threshold": t.threshold, "threshold_at": t.threshold_at.isoformat() if t.threshold_at else None,
            "result": t.result, "passed": t.passed, "result_at": t.result_at.isoformat() if t.result_at else None, "changed": t.changed or None}
