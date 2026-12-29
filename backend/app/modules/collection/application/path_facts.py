"""Що колекція повідомляє шляху: числа для вказівок, картки для моделі, картина для рішення ③, сторінки книги."""
from sqlalchemy.orm import Session

from app.modules.collection.application import board, items, needs, reviews, sales, trials
from app.modules.collection.domain.cards import AMOUNTS, ROLES, TEXTS, VERDICTS, lacking
from app.modules.finance.api import agreed_plan, half_sold, solved
from app.modules.journey.api import everyone_voted, number, short_list, votes
from app.modules.methods.api import demand_test_size
from app.shared.events import answer


def _names(xs) -> str | None:
    return short_list([x.name for x in xs])


def _average(rows: list, key) -> float | None:
    """Середнє, зважене кількістю. Без кількості речі рівні."""
    pairs = [(v, i.numbers.get("quantity") or 0) for i in rows if (v := key(i))]
    if not pairs:
        return None
    total = sum(q for _, q in pairs)
    return sum(v * q for v, q in pairs) / total if total else sum(v for v, _ in pairs) / len(pairs)


def _money(s: Session, pid: int, rows: list) -> dict:
    """Собівартість і націнка: у плані, за пропозиціями, справжні."""
    plan = agreed_plan(s, pid)
    got = solved(plan) if plan else None
    offer, real = _average(rows, lambda i: i.numbers.get("cost")), _average([i for i in rows if i.numbers.get("cost_real")], lambda i: i.numbers.get("cost_real"))
    price = _average(rows, lambda i: i.numbers.get("price")) or (got["price"] if got else None)
    real_price = _average([i for i in rows if i.numbers.get("cost_real")], lambda i: i.numbers.get("price")) or price
    # порівнюємо справжнє з тим, що обіцяли для тих самих речей, а не для всього переліку
    planned = _average([i for i in rows if i.numbers.get("cost_real")], lambda i: i.numbers.get("cost")) or (got["cost"] if got else None)
    return {"cost_plan": round(got["cost"]) if got else None, "cost_offer": round(offer) if offer else None, "cost_change": (offer - got["cost"]) / got["cost"] if got and offer else None,
            "markup_offer": price / offer if price and offer else None, "markup_plan": real_price / planned if real_price and planned else None, "markup_real": real_price / real if real_price and real else None}


def _half(s: Session, pid: int, rows: list) -> dict | None:
    """Якщо продасться половина. Беремо речі, які йдуть у партію, а поки не вирішено — усі."""
    plan = agreed_plan(s, pid)
    got = solved(plan) if plan else None
    ready = [i for i in items.in_batch(rows) if items.best_cost(i) and i.numbers.get("quantity")]
    if got is None or not ready:
        return None
    keep = got["net"] / got["price"]
    parts = [half_sold({}, (i.numbers.get("price") or got["price"]) * keep, items.best_cost(i) * i.numbers["quantity"], i.numbers["quantity"]) for i in ready]
    result = sum(p["result"] for p in parts)
    return {"result": result, "gap": max(0.0, -result), "frozen": sum(p["frozen"] for p in parts), "items": len(ready)}


def facts(s: Session, payload: dict) -> dict:
    pid, known = payload["project_id"], payload["known"]
    rows, tests, ballots = items.items_of(s, pid), trials.tests_of(s, pid), votes(s, pid)
    alive = {i.id for i in rows}
    tests = [t for t in tests if t.item_id in alive]
    role = lambda r: [i for i in rows if i.role == r]  # noqa: E731
    sums, ours, pics = items.totals(s, pid), needs.ours(s, pid), [i for i in board.images_of(s, pid) if not i.archived and i.kind == "mood"]
    ours_ids, same = {i.id for i in ours}, board.board(s, pid)["sameness"]
    small = items.min_batch(s, pid)
    label = {i.id: i.name for i in rows}
    bare, by_word = [i for i in rows if lacking(i.card, i.numbers)], [i for i in rows if i.card.get("material") and i.card.get("material_from", "seller") == "seller"]
    under = [i for i in rows if small and i.numbers.get("quantity") and i.numbers["quantity"] < small]
    open_must = [t for t in tests if t.must and not t.passed]
    changed = [t for t in tests if t.changed] + [i for i in rows if i.demand.get("changed")]
    own_only = [i for i in rows if i.worn and all(w["audience"] == "own" for w in i.worn)]
    rounds = [i for i in rows if len(i.rounds) > 3]
    shown = {i.id: r for i in rows if (r := trials.demand_result(i))}
    few = [i for i in rows if i.id in shown and shown[i.id]["outcome"] == "few" and shown[i.id]["measured"] and i.demand["seen"] < shown[i.id]["need"]]
    liked = lambda i: (i.demand.get("likes") or 0) + (i.demand.get("signups") or 0) > 0  # noqa: E731
    cold = [i for i in rows if i.id in shown and liked(i) and i.demand.get("orders") == 0]
    clicks = [i for i in rows if i.id in shown and liked(i) and "orders" not in i.demand]
    photo = [i for i in rows if i.id in shown and i.demand.get("how") == "photo" and (liked(i) or i.demand.get("orders"))]
    split = [i for i in rows if (v := ballots.get(str(i.id))) and v["yes"] and v["no"]] if everyone_voted(s, pid) else []
    rate = lambda xs: [shown[i.id]["rate"] for i in xs if i.id in shown and shown[i.id]["measured"]]  # noqa: E731
    half = _half(s, pid, rows)
    heavy = max((x for x in sums["items"] if x["money"]), key=lambda x: (x["id"] in ours_ids, x["money"]), default=None)
    snap, sold = sales.latest(s, pid), sales.positions(s, pid, known.get("production_weeks"))
    gone, short = [p for p in sold if p["sold_out"]], [p for p in sold if p["short"]]
    pace = lambda r: [p["per_week"] for p in sold if p["role"] == r and p["per_week"]]  # noqa: E731
    weak = [p for p in sold if p["weak"] and p["after"] == "keep"]
    potential = [p["demand"] for p in gone if p["demand"]]
    return {
        "items_count": len(rows), "items_over_budget": round(sums["over"]) if sums["over"] is not None else None, "items_money": round(sums["money"]),
        "our_items_share": len(ours) / len(rows) if rows else None, "our_items_money": round(sum(x["money"] or 0 for x in sums["items"] if x["id"] in ours_ids)),
        "statement_items": len(role("statement")), "base_items": len(role("base")), "trend_color_items": sum(bool(i.card.get("trend_color")) for i in rows),
        "images_without_caption": sum(not i.caption.strip() for i in pics), "same_brand_refs": same["count"], "same_brand_name": next((i.source for i in pics if i.source.strip().lower() == same["top"]), None),
        "specs_incomplete": len(bare), "specs_incomplete_names": _names(bare), "materials_by_word": len(by_word), "materials_by_word_names": _names(by_word),
        "complex_share": sum(bool(i.card.get("complex")) for i in rows) / len(rows) if rows else None,
        "matrix_over_budget": round(sums["over"]) if sums["over"] is not None else None, "matrix_cut": heavy["name"] if heavy else None,
        "below_min_batch": len(under), "below_min_batch_names": _names(under),
        "sizes_by_guess": sum(bool(i.numbers.get("sizes")) and i.card.get("sizes_from", "guess") == "guess" for i in rows),
        "tests_count": len(tests), "tests_without_threshold": sum(not t.threshold for t in tests), "tests_open": sum(t.passed is None for t in tests), **_money(s, pid, rows),
        "expensive_mockups": sum(i.card.get("mockup") == "real" for i in rows), "worn_count": sum(len(i.worn) for i in rows), "demand_count": len(shown),
        "items_undecided": sum(not i.verdict for i in rows),
        "must_tests_open": len(open_must), "must_tests_names": short_list([f"{label[t.item_id]}: {t.name}" for t in open_must]),
        "thresholds_changed": len(changed), "thresholds_changed_names": short_list([f"{label[t.item_id]}: {t.name}" if hasattr(t, "item_id") else f"{t.name}: попит" for t in changed]),
        "worn_only_own": len(own_only), "worn_only_own_names": _names(own_only), "many_rounds": len(rounds), "many_rounds_names": _names(rounds),
        "dev_per_unit": round(sum(r["spent"] for r in rounds[0].rounds) / (rounds[0].numbers.get("quantity") or small or 1)) if rounds else None,
        "demand_few": len(few), "demand_few_names": _names(few), "demand_few_did": few[0].demand.get("orders", 0) if few else None, "demand_few_seen": few[0].demand["seen"] if few else None,
        "demand_needed": shown[few[0].id]["need"] if few else demand_test_size(0.02, 0.04),
        "likes_no_orders": len(cold), "likes_no_orders_names": _names(cold), "demand_only_clicks": len(clicks), "demand_only_clicks_names": _names(clicks),
        "judged_by_photo": len(photo), "judged_by_photo_names": _names(photo), "votes_split": len(split), "votes_split_names": _names(split), "small_batch_note": trials.small_batch(s, pid, split[0]) if split else None,
        "half_sold_result": round(half["result"]) if half else None, "half_sold_gap": round(half["gap"]) if half else None,
        "trial_beats_base": bool(rate(role("trial")) and rate(role("base")) and max(rate(role("trial"))) > max(rate(role("base")))),
        "sales_positions": len(sold), "sold_out": len(gone), "sold_out_names": short_list([p["name"] for p in gone]), "sold_out_demand": sum(potential) if potential else None,
        "stock_short": len(short), "stock_short_names": short_list([p["name"] for p in short]), "trial_outsold_base": bool(pace("trial") and pace("base") and max(pace("trial")) > max(pace("base"))),
        "weak_kept": len(weak), "weak_kept_names": short_list([p["name"] for p in weak]),
        "buyers": snap.buyers if snap and snap.buyers is not None else None, "repeat_share": snap.repeat / snap.buyers if snap and snap.buyers and snap.repeat is not None else None,
    }


def _card_text(i) -> str:
    lines = [f"{TEXTS[k][0]}: {v}" for k, v in i.card.items() if k in TEXTS]
    lines += [f"{AMOUNTS[k]}: {i.numbers[k]:g}" for k in ("price", "cost") if i.numbers.get(k)]
    return "\n".join([f"Роль: {ROLES[i.role]}", *lines])


def texts(s: Session, payload: dict) -> dict:
    pid, n = payload["project_id"], payload["step"]
    out = []
    if n in (6, 7, 8, 9):
        out += [{"title": f"Річ «{i.name}»", "text": _card_text(i)} for i in items.items_of(s, pid)]
    if n == 6:
        captions = [i.caption for i in board.images_of(s, pid) if i.caption and not i.archived]
        out += [{"title": "Підписи на дошці", "text": "\n".join(captions)[:3000]}] if captions else []
    if n in (10, 11) and (snap := sales.latest(s, pid)):
        out.append({"title": f"Знімок продажів на {snap.day}", "text": "\n".join(f"{r['name']}: продано {r['sold']:g}, лишилося {r['stock']:g}" for r in snap.rows[:40])})
        if snap.asked_for:
            out.append({"title": "Що питали, а в нас не було", "text": snap.asked_for})
    if n in (10, 11) and (said := reviews.texts_of(s, pid)):
        out.append({"title": "Відгуки покупців", "text": "\n".join(said)[:4000]})
    return {"texts": out}


def evidence(s: Session, payload: dict) -> dict:
    """Точка рішення ③: тести, попит, гроші."""
    if payload["decision"] != 3:
        return {}
    pid = payload["project_id"]
    out = {"for": [], "against": [], "margins": []}
    say = lambda side, title, text, source="зразки": out[side].append({"title": title, "text": text, "source": source, "quotes": []})  # noqa: E731
    rows, linked = items.items_of(s, pid), {x.item_id for x in needs.links_of(s, pid)}
    for i in rows:
        ts = [t for t in trials.tests_of(s, pid, i.id) if t.must]
        bad = [t.name for t in ts if t.passed is False]
        undone = [t.name for t in ts if t.passed is None]
        if bad:
            say("against", i.name, f"не пройшла: {', '.join(bad)}.", "тести")
        if undone:
            say("against", i.name, f"ще не перевірено: {', '.join(undone)}.", "тести")
        if ts and not bad and not undone:
            say("for", i.name, f"пройшла всі обов'язкові тести ({len(ts)}).", "тести")
        if d := trials.demand_result(i):
            fact = f"замовили {i.demand.get('orders', 0)} із {i.demand['seen']}"
            say("for" if d["outcome"] == "passed" else "against", i.name, f"{fact}: {d['label']}.", "попит")
            if d["outcome"] == "passed" and d["low"] is not None:
                say("margins", i.name, f"Навіть за обережною оцінкою замовляє {d['low']:.1%}, а поріг {i.demand['p0']:.1%}.", "попит")
        if i.id not in linked:
            say("against", i.name, "жодна потреба людей за нею не стоїть, це ваше рішення.", "нитка")
    if half := _half(s, pid, rows):
        g = lambda x: number(round(x))  # noqa: E731
        say("against" if half["result"] < 0 else "for", "Якщо продасться половина", f"бракуватиме {g(half['gap'])} грн." if half["result"] < 0 else f"гроші за партію повернуться, і лишиться {g(half['result'])} грн.", "розрахунок")
        say("margins", "Скільки заморозимо", f"У непроданій половині лишиться {g(half['frozen'])} грн.", "розрахунок")
    return out


def pages(s: Session, payload: dict) -> dict:
    pid = payload["project_id"]
    rows = items.items_of(s, pid)
    if not rows and not board.images_of(s, pid):
        return {}
    we, people, calc = ({"ground": g, "ground_label": n} for g, n in (("we_decided", "ми вирішили"), ("people_said", "люди сказали"), ("calculated", "порахували")))
    show = lambda x: number(x) if x is not None else ""  # noqa: E731
    links: dict[int, list[str]] = {}
    for x in sorted(needs.links_of(s, pid), key=lambda x: -x.strength):
        links.setdefault(x.item_id, []).append(x.need)
    out, sums = [], items.totals(s, pid)
    pics = [i for i in board.images_of(s, pid) if i.kind == "mood" and not i.archived and i.caption]
    if pics:
        out.append({"key": "moodboard", "title": "Мудборд: що важливо в кожному зображенні", **we, "images": [{"id": i.id, "caption": i.caption, **({"data": i.data} if payload.get("files") else {})} for i in pics]})
    if rows:
        out.append({"key": "items_table", "title": "Речі та їхні ролі", **we, "table": {"head": ["Річ", "Роль", "Для кого й навіщо", "Чому вона є"],
                    "rows": [[i.name, ROLES[i.role], i.card.get("about", ""), links[i.id][0] if i.id in links else f"Наше рішення{': ' + i.ours if i.ours else ''}"] for i in rows]}})
        out.append({"key": "item_numbers", "title": "Скільки це коштує", **calc, "table": {"head": ["Річ", "Кількість", "Собівартість", "Ціна", "Разом"],
                    "rows": [[x["name"], show(x["quantity"]), show(x["cost"]), show(x["price"]), show(x["money"])] for x in sums["items"]]},
                    "note": f"Разом {number(round(sums['money']))} грн" + (f", бюджет партії {number(round(sums['budget']))} грн." if sums["budget"] else ".") + (" Де числа ще немає, взято з бізнес-плану." if sums["borrowed"] else "")})
        for i in rows:
            card = [[TEXTS[k][0], i.card[k]] for k in TEXTS if i.card.get(k) and k != "about"]
            if i.numbers.get("sizes"):
                card.append(["Розміри", ", ".join(f"{z}: {n}" for z, n in i.numbers["sizes"].items() if n)])
            if card:
                out.append({"key": "spec", "title": f"{i.name}: завдання для зразка", **(people if i.id in links else we), "table": {"head": ["Що", "Як має бути"], "rows": card}})
        tests = [[i.name, t.name + (" (обов'язковий)" if t.must else ""), t.threshold or "порога немає", t.result, {True: "пройдено", False: "не пройдено", None: ""}[t.passed]] for i in rows for t in trials.tests_of(s, pid, i.id)]
        verdicts = [[i.name, VERDICTS[i.verdict], show(i.numbers.get("quantity")), i.card.get("verdict_reason", "")] for i in items.items_of(s, pid, dropped=True) if i.verdict]
    else:
        tests = verdicts = []
    batch = [{"key": "tests", "title": "Тести й пороги", **we, "table": {"head": ["Річ", "Тест", "Поріг", "Результат", "Висновок"], "rows": tests}}] if tests else []
    if verdicts:
        batch.append({"key": "verdicts", "title": "Рішення про кожну річ", **we, "table": {"head": ["Річ", "Рішення", "Штук", "Чому"], "rows": verdicts}})
    lessons = []
    if sold := sales.positions(s, pid):
        lessons.append({"key": "sales", "title": f"Продажі на {sales.latest(s, pid).day}", **calc, "table": {"head": ["Річ", "Продано", "Лишилося", "Частка партії"], "rows": [[p["name"], show(p["sold"]), show(p["stock"]), f"{p['share']:.0%}" if p["share"] is not None else ""] for p in sold]}})
    return {k: v for k, v in (("collection", out), ("batch", batch), ("lessons", lessons)) if v}


def real_cost(s: Session, payload: dict) -> dict:
    """Справжні числа партії для бізнес-плану. Де справжньої собівартості ще немає, стоїть пропозиція виробника."""
    rows = [i for i in items.in_batch(items.items_of(s, payload["project_id"])) if items.best_cost(i)]
    known = [i for i in rows if i.numbers.get("cost_real")]
    if not known:
        return {}
    priced = all(i.numbers.get("price") for i in rows)
    return {"items": len(known), "of": len(rows), "cost": _average(rows, items.best_cost), "price": _average(rows, lambda i: i.numbers["price"]) if priced else None,
            "batch": sum(i.numbers["quantity"] for i in rows) if all(i.numbers.get("quantity") for i in rows) else None}


answer("RealCost", real_cost)
answer("JourneyFacts", facts)
answer("JourneyTexts", texts)
answer("JourneyEvidence", evidence)
answer("BookPages", pages)
