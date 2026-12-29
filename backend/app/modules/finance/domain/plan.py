"""Рахунок за місяцями. Чисті функції: числа на вхід, числа на вихід, та сама логіка у формулах xlsx."""
from collections.abc import Mapping, Sequence

from app.modules.methods.api import break_even, cash_flow, markup, sensitivity, unit_cost, unit_net

MONTHS = 12
SCENARIOS = {"slow": ("удвічі повільніше", 0.5), "plan": ("за планом", 1.0), "fast": ("у півтора раза швидше", 1.5)}
RESERVE_MONTHS, RESERVE_SHARE = 6, 0.2
OWN_SHOP = {"name": "свій сайт", "share": 100, "commission": 0, "delivery": 0, "cod": 0}
PERCENTS = ("defects", "inflation", "tax", "acquiring", "ads")


def cost_of(v: Mapping[str, float]) -> float:
    return unit_cost(v["material"], v["work"], v["packaging"], v["inflation"], v["defects"])


def channel_rows(v: Mapping[str, float], channels: Sequence[Mapping]) -> list[dict]:
    """Що лишається з однієї речі в кожному каналі."""
    cost, out = v.get("cost") or cost_of(v), []
    for c in channels or [OWN_SHOP]:
        net = unit_net(v["price"], (c.get("commission") or 0) / 100, v["acquiring"], v["tax"], v["ads"], c.get("delivery") or 0, c.get("cod") or 0)
        out.append({"name": c["name"], "share": c.get("share") or 0, "net": net, "left": net - cost})
    return out


def average_net(rows: Sequence[Mapping]) -> float:
    """Середній дохід з речі за часткою каналів. Якщо частки не вказано, канали рівні."""
    total = sum(r["share"] for r in rows)
    return sum(r["net"] * r["share"] for r in rows) / total if total else sum(r["net"] for r in rows) / len(rows)


def months(v: Mapping[str, float], net: float, cost: float, speed: float) -> list[dict]:
    """Перший місяць — підготовка й партія, продажі з другого. Дошиваємо, коли залишку не вистачить на наступний місяць."""
    first = v["batch"] * cost + v["samples"] + v["shoot"] + v["trademark"] + v["fixed"]
    stock, rows = v["batch"], [{"sold": 0.0, "income": 0.0, "batch": v["batch"] * cost, "out": first, "stock": v["batch"]}]
    want = v["sales"] * speed
    for t in range(2, MONTHS + 1):
        sold = min(stock, want)
        left = stock - sold
        more = v["batch"] if left < want and t < MONTHS else 0
        stock = left + more
        rows.append({"sold": sold, "income": sold * net, "batch": more * cost, "out": more * cost + v["fixed"] + v["payout"], "stock": stock})
    return rows


def scenario(v: Mapping[str, float], net: float, cost: float, speed: float) -> dict:
    rows = months(v, net, cost, speed)
    flow = cash_flow([r["income"] - r["out"] for r in rows], v["own"])
    negative = next((i + 1 for i, b in enumerate(flow["balance"]) if b < 0), None)
    second = next((i for i, r in enumerate(rows) if i and r["batch"]), None)
    return {"rows": [{**r, "month": i + 1, "balance": b} for i, (r, b) in enumerate(zip(rows, flow["balance"]))], "lowest": min(flow["balance"]),
            "lowest_month": flow["deepest_month"], "negative_month": negative, "payback_month": flow["payback_month"],
            "second_batch": {"month": second + 1, "enough": flow["balance"][second] >= 0} if second else None}


def solve(v: Mapping[str, float], channels: Sequence[Mapping], target: float | None = None) -> dict:
    """Увесь розрахунок. v — числа в частках і гривнях, без порожніх. v["cost"] заміняє собівартість зі складових."""
    cost = v.get("cost") or cost_of(v)
    rows = channel_rows(v, channels)
    net = average_net(rows)
    left = net - cost
    launch = v["batch"] * cost + v["samples"] + v["shoot"] + v["trademark"]
    need = launch + RESERVE_MONTHS * v["fixed"]
    lines = {k: {"title": t, **scenario(v, net, cost, speed)} for k, (t, speed) in SCENARIOS.items()}
    profit = v["sales"] * left - v["fixed"]
    # складові собівартості впливають через неї, тому беремо їх окремо лише тоді, коли вони відомі
    parts = {"price": v["price"], **({k: v[k] for k in ("material", "work", "packaging", "defects")} if not v.get("cost") else {"cost": cost}), "tax": v["tax"], "acquiring": v["acquiring"], "ads": v["ads"]}
    drivers = sensitivity(parts, lambda n: _left({**v, **n}, channels))
    return {"cost": cost, "price": v["price"], "channels": rows, "net": net, "left": left, "markup": markup(v["price"], cost, target) if cost > 0 else None,
            "break_even": break_even(v["fixed"], left, v["price"]), "launch": launch, "need": need, "need_with_reserve": need * (1 + RESERVE_SHARE),
            "reserve_months": max(0, int((v["own"] - launch) // v["fixed"])) if v["fixed"] else None, "reserve_share": max(0.0, (v["own"] - need) / need) if need else 0.0,
            "scenarios": lines, "profit": profit, "profit_share": left / v["price"] if v["price"] else None,
            "drivers": [{"key": d["key"], "effect": d["effect"] / abs(left), "up": d["up"], "down": d["down"]} for d in drivers] if left else []}


def _left(v: Mapping[str, float], channels: Sequence[Mapping]) -> float:
    rows = channel_rows(v, channels)
    return average_net(rows) - (v.get("cost") or cost_of(v))


def lowest_when_slow(v: Mapping[str, float], channels: Sequence[Mapping]) -> float:
    """Найнижчий залишок за рік. Для тисяч сценаріїв."""
    cost = v.get("cost") or cost_of(v)
    net, low, balance = average_net(channel_rows(v, channels)), float("inf"), v["own"]
    for r in months(v, net, cost, 1.0):
        balance += r["income"] - r["out"]
        low = min(low, balance)
    return low


def half_sold(v: Mapping[str, float], net: float, total_cost: float, units: float) -> dict:
    """Скільки грошей заморозимо, якщо за сезон продасться половина партії."""
    result = units / 2 * net - total_cost
    return {"result": result, "gap": max(0.0, -result), "frozen": total_cost / 2}
