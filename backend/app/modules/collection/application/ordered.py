"""«Партія замовлена»: пройдений шлях на одній сторінці. Що вирішили, на чому це тримається, що лишилося здогадом."""
from sqlalchemy.orm import Session

from app.modules.collection.application import items, needs, trials
from app.modules.finance.api import view as money
from app.modules.journey.api import by_slot, counted, current_decisions, decision_out, forecasts, number, project_steps
from app.modules.prioritization.api import signals

MAIN = ("idea", "audience", "proposition", "concept", "price", "money_decision", "batch_decision")


def _item(s: Session, project_id: int, i, need: dict | None, linked: bool, cost: dict) -> dict:
    solid, guess = [], []
    if need:
        said = f"зі слів {counted(need['n_respondents'], 'людини', 'людей', 'людей')}: {need['claim'].rstrip('.')}"
        solid.append(said) if need["level"] >= 2 else guess.append(f"потреба ще не підтверджена, {said}")
    elif not linked:
        guess.append("слів людей за нею немає, це ваше рішення" + (f": {i.ours}" if i.ours else ""))
    tests = trials.tests_of(s, project_id, i.id)
    if passed := [t.name for t in tests if t.passed]:
        solid.append(f"перевірки пройдено: {', '.join(passed)}")
    if bad := [t.name for t in tests if t.passed is False]:
        guess.append(f"перевірки не пройдено: {', '.join(bad)}")
    if undone := [t.name for t in tests if t.passed is None]:
        guess.append(f"не перевіряли: {', '.join(undone)}")
    d = trials.demand_result(i)
    if d is None or not d["measured"]:
        guess.append("чи заплатять за неї, не перевіряли")
    else:
        fact = f"замовили {i.demand['orders']} із {i.demand['seen']}"
        solid.append(f"{fact}, вашу межу пройдено") if d["outcome"] == "passed" else guess.append(f"{fact}: {d['label']}" + (f", треба показати щонайменше {number(d['need'])}" if d["outcome"] == "few" else ""))
    solid.append("собівартість справжня, зі зразка") if i.numbers.get("cost_real") else guess.append("собівартість ще не зі зразка")
    return {"id": i.id, "name": i.name, "quantity": cost.get("quantity"), "money": cost.get("money"), "solid": solid, "guess": guess}


def ordered(s: Session, project_id: int) -> dict:
    d = by_slot(s, project_id, "batch_decision")
    if d is None or d.option not in ("order", "less"):
        return {"ready": False}
    batch = [i for i in items.items_of(s, project_id) if i.verdict == "batch"]
    sums = {x["id"]: x for x in items.totals(s, project_id)["items"]}
    said = {x["claim"]: x for x in signals(s, project_id)["signals"]}
    links = sorted(needs.links_of(s, project_id), key=lambda x: -x.strength)
    first = {i.id: next((x.need for x in links if x.item_id == i.id), None) for i in batch}
    rows = [_item(s, project_id, i, said.get(first[i.id]), first[i.id] is not None, sums.get(i.id, {})) for i in batch]
    titles = {t.id: t.title for x in project_steps(s, project_id).values() for t in x.topics}
    made = [{**decision_out(x), "title": titles[x.topic_id], "statement": "; ".join(y.strip() for y in x.statement.splitlines() if y.strip())} for x in current_decisions(s, project_id) if x.outcome != "later" and x.topic_id in titles and x.statement]
    brief = lambda x: {k: x[k] for k in ("step", "topic_id", "title", "statement", "ground_label")}  # noqa: E731
    plan = money(s, project_id)
    return {"ready": True, "decision": {k: decision_out(d)[k] for k in ("statement", "reason", "created_at")}, "items": rows,
            "units": sum(x["quantity"] or 0 for x in rows), "money": sum(x["money"] or 0 for x in rows),
            "path": [brief(x) for x in made if x["slot"] in MAIN and x["outcome"] == "agreed"],
            "unsure": [brief(x) for x in made if x["outcome"] == "check" or x["ground"] == "assumption"],
            "numbers": [a["title"] for a in plan["asked"] if (plan["numbers"].get(a["id"]) or {}).get("precision") == "guess"],
            "forecasts": [{"statement": f["statement"], "probability": f["probability"]} for f in forecasts(s, project_id) if f["came_true"] is None and f["step"] in (5, 8)]}
