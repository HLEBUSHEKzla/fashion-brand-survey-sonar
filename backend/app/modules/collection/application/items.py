"""Речі колекції: картка, числа, правки, носіння, рішення."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.collection.domain.cards import AMOUNTS, CHOICES, COMMON_TESTS, ROLES, TEXTS, TICKS, VERDICTS, AFTER, lacking
from app.modules.collection.infrastructure.models import ImageRow, ItemRow, ItemTestRow, NeedLinkRow
from app.modules.finance.api import agreed_plan, current, solved, values
from app.modules.ideas.api import add as add_idea, listing as ideas
from app.modules.journey.api import all_packs, mark_changed, pack_ids, sheet
from app.modules.methods.api import bigger_order, season_result
from app.shared.db import utcnow

LIMIT = 40


def items_of(s: Session, project_id: int, dropped: bool = False) -> list[ItemRow]:
    rows = s.scalars(select(ItemRow).where(ItemRow.project_id == project_id).order_by(ItemRow.id))
    return [i for i in rows if dropped or i.verdict != "drop"]


def find(s: Session, project_id: int, item_id: int) -> ItemRow:
    row = s.get(ItemRow, item_id)
    if row is None or row.project_id != project_id:
        raise KeyError(item_id)
    return row


def noted(s: Session, project_id: int) -> list[dict]:
    """Ідеї, записані ще до речей. Те, що вже стало річчю, вдруге не показуємо."""
    known = {i.name.strip().lower() for i in items_of(s, project_id, dropped=True)}
    rows = [{"title": x["title"].strip()[:120], "about": x["description"].strip()[:2000]} for x in ideas(s, project_id)]
    return [x for x in rows if x["title"].lower() not in known]


def add(s: Session, project_id: int, name: str, role: str = "base", about: str = "") -> ItemRow:
    name = name.strip()[:120]
    if not name:
        raise ValueError("Назвіть річ")
    if role not in ROLES:
        raise ValueError("Роль: основа, помітна річ, проба або доповнення")
    known = items_of(s, project_id, dropped=True)
    if any(i.name.lower() == name.lower() for i in known):
        raise ValueError("Річ із такою назвою вже є")
    if len(known) >= LIMIT:
        raise ValueError(f"Уже {LIMIT} речей. Для першого дропу це забагато")
    row = ItemRow(project_id=project_id, name=name, role=role, ours="", card={"about": about.strip()} if about.strip() else {}, numbers={}, rounds=[], worn=[], demand={}, verdict="", after="")
    s.add(row)
    s.commit()
    mark_changed(s, project_id, "items", f"додано річ «{name}»")
    return row


def _amount(key: str, raw) -> float | None:
    if raw in (None, ""):
        return None
    try:
        x = float(str(raw).replace(" ", "").replace("\u00a0", "").replace(",", "."))
    except ValueError:
        raise ValueError(f"«{AMOUNTS.get(key, 'Число')}»: тут потрібне число")
    if x < 0 or x != x or x == float("inf"):
        raise ValueError(f"«{AMOUNTS.get(key, 'Число')}»: число не може бути від'ємним")
    if key in ("quantity", "colors") and x != int(x):
        raise ValueError(f"«{AMOUNTS[key]}»: тут потрібне ціле число")
    return x


def update(s: Session, project_id: int, item_id: int, patch: dict) -> ItemRow:
    row = find(s, project_id, item_id)
    was = {"cost": best_cost(row), "list": (row.name, row.role, row.numbers.get("quantity"))}
    if patch.get("name", "").strip():
        row.name = patch["name"].strip()[:120]
    if "role" in patch:
        if patch["role"] not in ROLES:
            raise ValueError("Роль: основа, помітна річ, проба або доповнення")
        row.role = patch["role"]
    if "ours" in patch:
        row.ours = patch["ours"].strip()
    if "card" in patch:
        card = dict(row.card)
        for k, v in patch["card"].items():
            if k in TEXTS:
                card[k] = str(v or "").strip()[:2000]
            elif k in TICKS:
                card[k] = bool(v)
            elif k in CHOICES:
                if v and v not in CHOICES[k][1]:
                    raise ValueError(f"«{CHOICES[k][0]}»: немає такого варіанта")
                card[k] = v or ""
        row.card = {k: v for k, v in card.items() if v}
    if "numbers" in patch:
        numbers = dict(row.numbers)
        for k, v in patch["numbers"].items():
            if k in AMOUNTS:
                numbers[k] = _amount(k, v)
            elif k == "sizes":
                numbers[k] = {str(z)[:10]: int(_amount("quantity", n) or 0) for z, n in (v or {}).items()}
        row.numbers = {k: v for k, v in numbers.items() if v not in (None, {})}
    if "after" in patch:
        if patch["after"] and patch["after"] not in AFTER:
            raise ValueError("Після продажів: лишаємо, переробляємо або прибираємо")
        row.after = patch["after"]
    s.commit()
    if was["list"] != (row.name, row.role, row.numbers.get("quantity")):
        mark_changed(s, project_id, "items", f"змінилася річ «{row.name}»")
    if was["cost"] and best_cost(row) and was["cost"] != best_cost(row):
        mark_changed(s, project_id, "cost", f"собівартість речі «{row.name}» була {was['cost']:.0f} грн, стала {best_cost(row):.0f}")
    return row


def decide(s: Session, project_id: int, item_id: int, verdict: str, reason: str = "") -> ItemRow:
    row = find(s, project_id, item_id)
    if verdict and verdict not in VERDICTS:
        raise ValueError("Рішення про річ: у партію, доопрацювати або прибрати")
    if verdict == "drop" and row.verdict != "drop":
        # прибране не зникає: лишається в банку ідей разом із причиною
        add_idea(s, project_id, row.name, "\n".join(x for x in (row.card.get("about", ""), f"Чому не ввійшло: {reason.strip()}" if reason.strip() else "") if x), "")
        mark_changed(s, project_id, "items", f"річ «{row.name}» прибрано")
    row.verdict = verdict
    row.card = {**row.card, "verdict_reason": reason.strip()} if reason.strip() else row.card
    s.commit()
    return row


def remove(s: Session, project_id: int, item_id: int) -> None:
    row = find(s, project_id, item_id)
    for model in (ItemTestRow, NeedLinkRow):
        s.execute(delete(model).where(model.project_id == project_id, model.item_id == item_id))
    for img in s.scalars(select(ImageRow).where(ImageRow.project_id == project_id, ImageRow.item_id == item_id)):
        img.item_id = None
    s.delete(row)
    s.commit()
    mark_changed(s, project_id, "items", f"річ «{row.name}» видалено")


def add_round(s: Session, project_id: int, item_id: int, what: str, spent) -> ItemRow:
    row = find(s, project_id, item_id)
    if not what.strip():
        raise ValueError("Напишіть, що змінили в цьому колі")
    row.rounds = [*row.rounds, {"what": what.strip()[:500], "spent": _amount("cost", spent) or 0, "at": utcnow().date().isoformat()}]
    s.commit()
    return row


def add_worn(s: Session, project_id: int, item_id: int, who: str, audience: str, days, note: str) -> ItemRow:
    row = find(s, project_id, item_id)
    if audience not in ("own", "strangers"):
        raise ValueError("Позначте, чи людина вас знає")
    row.worn = [*row.worn, {"who": who.strip()[:40] or f"людина {len(row.worn) + 1}", "audience": audience, "days": _amount("quantity", days) or 0, "note": note.strip()[:1000]}]
    s.commit()
    return row


def cut_entry(s: Session, project_id: int, item_id: int, kind: str, at: int) -> ItemRow:
    row = find(s, project_id, item_id)
    rows = list(getattr(row, kind)) if kind in ("rounds", "worn") else None
    if rows is None or not 0 <= at < len(rows):
        raise KeyError(at)
    rows.pop(at)
    setattr(row, kind, rows)
    s.commit()
    return row


def best_cost(i: ItemRow) -> float | None:
    """Справжня собівартість, а поки її немає — пропозиція."""
    return i.numbers.get("cost_real") or i.numbers.get("cost")


def min_batch(s: Session, project_id: int) -> float | None:
    batches = [m["min_batch"] for m in sheet(s, project_id, "makers") if m.get("min_batch")]
    return min(batches, default=None) or sheet(s, project_id, "frame").get("min_batch")


def budget(s: Session, project_id: int) -> float | None:
    """Скільки грошей на першу партію закладено в план: партія × собівартість на момент рішення."""
    row = agreed_plan(s, project_id)
    got = solved(row) if row else None
    return values(row)["batch"] * got["cost"] if got else None


def totals(s: Session, project_id: int) -> dict:
    """Проста сума на перелік. Де ще немає числа, береться з плану, і це видно."""
    rows, row = items_of(s, project_id), agreed_plan(s, project_id)
    got = solved(row) if row else None
    small = min_batch(s, project_id)
    out, borrowed = [], False
    for i in rows:
        cost, qty = best_cost(i) or (got["cost"] if got else None), i.numbers.get("quantity") or small
        borrowed |= not best_cost(i) or not i.numbers.get("quantity")
        out.append({"id": i.id, "name": i.name, "role": i.role, "cost": cost, "quantity": qty, "money": cost * qty if cost and qty else None, "price": i.numbers.get("price") or (got["price"] if got else None)})
    money = sum(x["money"] or 0 for x in out)
    limit = budget(s, project_id)
    return {"items": out, "money": money, "budget": limit, "over": max(0.0, money - limit) if limit is not None and rows else None, "borrowed": borrowed and bool(rows),
            "unknown": [x["name"] for x in out if x["money"] is None]}


def in_batch(rows: list[ItemRow]) -> list[ItemRow]:
    """Речі, які йдуть у партію, а поки не вирішено — усі, про які ще думають."""
    return [i for i in rows if i.verdict == "batch"] or [i for i in rows if not i.verdict]


def season(s: Session, project_id: int) -> dict | None:
    """Що лишиться від партії, якщо 70% продати за повною ціною, а решту зі знижкою. Знижку називає команда."""
    plan = agreed_plan(s, project_id)
    got = solved(plan) if plan else None
    ready = [i for i in in_batch(items_of(s, project_id)) if best_cost(i) and i.numbers.get("quantity")]
    if got is None or not ready:
        return None
    cut = ((current(s, project_id).numbers.get("discount") or {}).get("value") or 0) / 100
    net = lambda i: (i.numbers.get("price") or got["price"]) * got["net"] / got["price"]  # noqa: E731
    parts = [season_result(i.numbers["quantity"], best_cost(i), net(i), net(i) * (1 - cut)) for i in ready]
    return {"discount": cut or None, "share": parts[0]["share"], "result": sum(p["result"] for p in parts) if cut else None, "all_full": sum(p["all_full"] for p in parts), "items": len(ready)}


def fivefold(s: Session, project_id: int) -> dict | None:
    """Попит уп'ятеро більший: скільки це грошей і скільки тижнів у цеху, який шиє найбільше."""
    rows = in_batch(items_of(s, project_id))
    known = [x for x in totals(s, project_id)["items"] if x["money"] and x["id"] in {i.id for i in rows}]
    if not known:
        return None
    shop = max((m for m in sheet(s, project_id, "makers") if m.get("capacity")), key=lambda m: m["capacity"], default={})
    row = current(s, project_id)
    v = values(row) if row else None
    return {**bigger_order(sum(x["quantity"] for x in known), sum(x["money"] for x in known), shop.get("capacity")), "maker": shop.get("name") or "", "capacity": shop.get("capacity"), "own": v["own"] if v else None}


def test_ideas(s: Session, project_id: int) -> list[dict]:
    packs = all_packs()
    own = [t.model_dump() for i in pack_ids(s, project_id) for t in packs[i].tests]
    return own or [{"name": n, "threshold": t, "must": m} for n, t, m in COMMON_TESTS]


def base_sizes(s: Session, project_id: int) -> dict[str, float]:
    packs = all_packs()
    return next((dict(packs[i].sizes) for i in pack_ids(s, project_id) if packs[i].sizes), {})


def out(i: ItemRow) -> dict:
    return {"id": i.id, "name": i.name, "role": i.role, "role_label": ROLES[i.role], "ours": i.ours, "card": i.card, "numbers": i.numbers, "rounds": i.rounds, "worn": i.worn, "demand": i.demand,
            "verdict": i.verdict, "verdict_label": VERDICTS.get(i.verdict, ""), "after": i.after, "after_label": AFTER.get(i.after, ""), "lacking": lacking(i.card, i.numbers),
            "markup": i.numbers["price"] / c if (c := best_cost(i)) and i.numbers.get("price") else None}
