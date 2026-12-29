"""Нитка від людини до речі: матриця «потреба × річ», набори в межах бюджету, «чому вона існує»."""
import random

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.collection.application import trials
from app.modules.collection.application.items import base_sizes, best_cost, budget, find, items_of, min_batch, totals
from app.modules.collection.infrastructure.models import NeedLinkRow
from app.modules.finance.api import agreed_plan, solved
from app.modules.ideas.api import listing as ideas
from app.modules.journey.api import sheet
from app.modules.methods.api import best_sets, param, random_combination, size_shares
from app.modules.prioritization.api import behavior_tests, named_sizes, signals

STRENGTH = {0: "ні", 1: "трохи", 3: "помітно", 9: "саме для цього"}
TOP = 10


def needs(s: Session, project_id: int) -> list[dict]:
    """Потреби — це висновки дослідження. Вага: скільки людей сказали і наскільки на це можна спиратися."""
    rows = [x for x in signals(s, project_id)["signals"] if (x.get("review") or {}).get("status") != "rejected"]
    rows.sort(key=lambda x: (-x["level"] * x["n_respondents"], x["key"]))
    total = sum(x["level"] * x["n_respondents"] for x in rows[:TOP]) or 1
    return [{"need": x["claim"], "title": x["title"], "key": x["key"], "level": x["level"], "level_label": x["level_label"], "people": x["n_respondents"],
             "weight": round(100 * x["level"] * x["n_respondents"] / total)} for x in rows[:TOP]]


def links_of(s: Session, project_id: int) -> list[NeedLinkRow]:
    return list(s.scalars(select(NeedLinkRow).where(NeedLinkRow.project_id == project_id, NeedLinkRow.strength > 0)))


def link(s: Session, project_id: int, item_id: int, need: str, strength: int, value: str = "") -> None:
    find(s, project_id, item_id)
    if strength not in STRENGTH:
        raise ValueError("Сила зв'язку: ні, трохи, помітно або саме для цього")
    if need not in {n["need"] for n in needs(s, project_id)}:
        raise KeyError(need)
    s.execute(delete(NeedLinkRow).where(NeedLinkRow.project_id == project_id, NeedLinkRow.item_id == item_id, NeedLinkRow.need == need))
    if strength:
        s.add(NeedLinkRow(project_id=project_id, item_id=item_id, need=need, strength=strength, value=value.strip()[:120]))
    s.commit()


def matrix(s: Session, project_id: int) -> dict:
    want, rows, links = needs(s, project_id), items_of(s, project_id), links_of(s, project_id)
    known = {n["need"] for n in want}
    grid = {(x.item_id, x.need): x for x in links}
    plan = agreed_plan(s, project_id)
    got = solved(plan) if plan else None
    limit, small = budget(s, project_id), min_batch(s, project_id)
    price = lambda i: (best_cost(i) or (got["cost"] if got else 0)) * (i.numbers.get("quantity") or small or 0)  # noqa: E731
    sets, why = [], ""
    if not limit:
        why = "Щоб скласти набори, потрібен бюджет партії з бізнес-плану."
    elif not want or not links:
        why = "Щоб скласти набори, позначте, яку потребу закриває кожна річ."
    elif len(rows) > param("item_sets", "max_items"):
        why = f"Перебираємо всі набори, тому працює до {param('item_sets', 'max_items')} речей."
    elif any(price(i) <= 0 for i in rows):
        why = "У речей бракує кількості або собівартості."
    else:
        names = {i.id: i.name for i in rows}
        pick = {str(i.id): (price(i), {n["need"]: grid[(i.id, n["need"])].strength if (i.id, n["need"]) in grid else 0 for n in want}) for i in rows}
        titles = {n["need"]: n["title"] for n in want}
        sets = [{"items": [names[int(k)] for k in x["items"]], "cost": x["cost"], "score": x["score"], "uncovered": [titles[n] for n in x["uncovered"]]} for x in best_sets({n["need"]: n["weight"] for n in want}, pick, limit)]
    return {"needs": want, "items": [{"id": i.id, "name": i.name, "role": i.role, "ours": i.ours} for i in rows], "strength": STRENGTH,
            "links": [{"item_id": x.item_id, "need": x.need, "strength": x.strength, "value": x.value} for x in links if x.need in known], "values": [v["name"] for v in sheet(s, project_id, "values") if v.get("name")],
            "nobody_covers": [n["title"] for n in want if not any(x.need == n["need"] for x in links)] if rows else [],
            "for_nobody": [i.name for i in rows if not any(x.item_id == i.id and x.need in known for x in links)], "sets": sets, "no_sets": why}


def ours(s: Session, project_id: int) -> list:
    """Речі, за якими немає потреби людей."""
    linked = {x.item_id for x in links_of(s, project_id)}
    return [i for i in items_of(s, project_id) if i.id not in linked]


def why(s: Session, project_id: int, item_id: int) -> dict:
    """«Чому вона існує»: від речі до слів людей і назад до продажу. Порваний ланцюг теж видно."""
    i = find(s, project_id, item_id)
    data = {x["claim"]: x for x in signals(s, project_id)["signals"]}
    mine = sorted((x for x in links_of(s, project_id) if x.item_id == item_id), key=lambda x: -x.strength)
    chain = []
    tie = lambda name, text, **more: chain.append({"name": name, "text": text, "missing": not text, "quotes": [], **more})  # noqa: E731
    sig = data.get(mine[0].need) if mine else None
    hyps = {k: h for h in signals(s, project_id)["hypotheses"] for k in h["signal_keys"]} if sig else {}
    hyp = hyps.get(sig["key"]) if sig else None
    tie("Припущення", hyp["text"] if hyp else "")
    tie("Потреба", sig["claim"] if sig else (mine[0].need if mine else ""), label=sig["level_label"] if sig else "", level=sig["level"] if sig else 0, people=sig["n_respondents"] if sig else 0,
        quotes=[{"quote": e["quote"], "who": e["respondent"]} for e in sig["evidence"][:3]] if sig else [], against=[{"quote": e["quote"], "who": e["respondent"]} for e in sig["counter_evidence"][:2]] if sig else [])
    checks = [t for t in behavior_tests(s, project_id) if sig and t["claim"] == sig["claim"]]
    value = next((x.value for x in mine if x.value), "")
    tie("Цінність", value)
    action = next((v.get("action", "") for v in sheet(s, project_id, "values") if v.get("name") == value), "") if value else ""
    tie("Правило", action or next((t["rule"] for t in sheet(s, project_id, "touch") if t.get("touchpoint") == "product" and t.get("rule")), ""))
    tie("Річ", i.name + (f": {i.card['about']}" if i.card.get("about") else ""))
    tie("Характеристика", "; ".join(i.card[k] for k in ("material", "fit", "details") if i.card.get(k)))
    done = [t for t in trials.tests_of(s, project_id, item_id)]
    tie("Тест", "; ".join(f"{t.name}: {'пройдено' if t.passed else 'не пройдено' if t.passed is False else 'ще не робили'}" for t in done))
    from app.modules.collection.application.sales import sold_of  # знімок продажів залежить від цього файла
    tie("Продаж", sold_of(s, project_id, item_id))
    cost = next((x for x in totals(s, project_id)["items"] if x["id"] == i.id), {})
    return {"id": i.id, "name": i.name, "stake": {k: cost.get(k) for k in ("quantity", "cost", "money")}, "ours": i.ours if not mine else "", "from_people": bool(mine), "chain": chain, "needs": [{"need": x.need, "strength": STRENGTH[x.strength]} for x in mine], "deeds": len(checks)}


def combos(s: Session, project_id: int, seed: int | None = None) -> dict:
    """Випадкове поєднання матеріал × річ × тема з ваших списків."""
    boxes = sheet(s, project_id, "boxes")
    parts = {k: [x.strip() for x in str(boxes.get(k, "")).split(",") if x.strip()] for k in ("material", "item", "theme")}
    parts["item"] = list(dict.fromkeys(parts["item"] + [x["title"] for x in ideas(s, project_id)][:20]))
    empty = [n for k, n in (("material", "матеріали"), ("item", "речі"), ("theme", "теми")) if not parts[k]]
    seed = random.randrange(1_000_000) if seed is None else seed
    return {"seed": seed, "empty": empty, "mix": None if empty else random_combination(parts, seed), "total": len(parts["material"]) * len(parts["item"]) * len(parts["theme"])}


def size_hint(s: Session, project_id: int) -> dict:
    """Сітка розмірів: базова категорії, поправлена на те, що назвали люди."""
    named, base = named_sizes(s, project_id), base_sizes(s, project_id)
    if not base and not named:
        return {"named": {}, "shares": {}, "people": 0}
    base = base or {k: 1 for k in named}
    alike = {k: v for k, v in named.items() if k in base}
    return {"named": named, "shares": size_shares(alike, base), "people": sum(named.values())}
