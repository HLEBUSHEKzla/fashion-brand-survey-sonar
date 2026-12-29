"""Гроші: собівартість, внесок одиниці, вихід у нуль, рух грошей, сценарії, знижка. Лише стандартна арифметика."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import ceil

import numpy as np

from app.modules.methods.domain.registry import param
from app.modules.methods.domain.registry_goods import FULL_PRICE


def unit_cost(material: float, work: float, packaging: float, inflation: float = 0.0, defects: float = 0.0) -> float:
    if min(material, work, packaging, inflation, defects) < 0 or defects >= 1:
        raise ValueError("Витрати не від'ємні, брак менший за 100%")
    return (material + work + packaging) * (1 + inflation) / (1 - defects)


def unit_net(price: float, commission: float = 0.0, acquiring: float = 0.0, tax: float = 0.0, ads: float = 0.0,
             delivery: float = 0.0, cod: float = 0.0) -> float:
    """Чистий дохід з одиниці в каналі продажу."""
    return price * (1 - commission - acquiring - tax - ads) - delivery - cod


def break_even(fixed: float, margin: float, price: float) -> dict | None:
    """Скільки штук на місяць покриває постійні витрати. None — внесок не додатний, нуля не досягти."""
    if margin <= 0:
        return None
    units = ceil(round(fixed / margin, 9))
    return {"units": units, "revenue": units * price}


def markup(price: float, cost: float, target: float | None = None) -> dict:
    if cost <= 0:
        raise ValueError("Собівартість має бути більшою за нуль")
    goal = target or param("markup", "target")
    return {"markup": price / cost, "target": goal, "price_for_target": cost * goal, "cost_for_target": price / goal,
            "below": price / cost < goal - 1e-9}


def cash_flow(net: Sequence[float], start: float = 0.0) -> dict:
    """Залишок по місяцях, найглибша точка і перший місяць, коли вкладене повернулося."""
    balance, rows = start, []
    for x in net:
        balance += x
        rows.append(balance)
    if not rows:
        return {"balance": [], "deepest": 0.0, "deepest_month": None, "negative_months": 0, "payback_month": None}
    low = min(rows)
    dipped = next((i for i, b in enumerate(rows) if b < start), None)
    payback = next((i + 1 for i, b in enumerate(rows) if dipped is not None and i > dipped and b >= start), None)
    return {"balance": rows, "deepest": min(0.0, low), "deepest_month": rows.index(low) + 1,
            "negative_months": sum(b < 0 for b in rows), "payback_month": payback}


def sensitivity(numbers: Mapping[str, float], result, step: float = 0.1) -> list[dict]:
    """Що впливає найбільше: кожне число по черзі ±step, решта без змін. result — функція від словника чисел."""
    base = result(dict(numbers))
    rows = []
    for k, v in numbers.items():
        if not v:
            continue
        up, down = result({**numbers, k: v * (1 + step)}), result({**numbers, k: v * (1 - step)})
        rows.append({"key": k, "up": up, "down": down, "effect": max(abs(up - base), abs(down - base))})
    return sorted(rows, key=lambda r: -r["effect"])


def corrected_price(stated: float, bias: float | None = None) -> float:
    """Поправка ціни з опитування: люди завищують суму, яку готові платити."""
    b = param("hypothetical_bias", "bias") if bias is None else bias
    if b <= -1:
        raise ValueError("Поправка має бути більшою за −100%")
    return stated / (1 + b)


def discount_effect(price: float, cost: float, share_costs: float, discount: float, fixed_per_unit: float = 0.0) -> dict:
    """У скільки разів більше треба продати, щоб знижка не зменшила прибуток."""
    if not 0 <= discount < 1:
        raise ValueError("Знижка від 0 до 100%")
    m = price * (1 - share_costs) - fixed_per_unit - cost
    md = price * (1 - discount) * (1 - share_costs) - fixed_per_unit - cost
    return {"margin": m, "margin_discounted": md, "times": m / md if md > 0 and m > 0 else None}


def season_result(units: float, cost: float, net_full: float, net_sale: float, share: float = FULL_PRICE) -> dict:
    """Партія розпродана: частка share без знижки, решта зі знижкою. net_* — чистий дохід з однієї речі."""
    if not 0 <= share <= 1:
        raise ValueError("Частка від 0 до 100%")
    return {"result": units * (share * net_full + (1 - share) * net_sale - cost), "all_full": units * (net_full - cost), "share": share}


def chance_at_least(bad: float, likely: float, good: float, target: float) -> float:
    """Імовірність, що число буде не меншим за target, за трьома оцінками (трикутний розподіл)."""
    lo, hi = min(bad, good), max(bad, good)
    if not lo <= likely <= hi:
        raise ValueError("Найімовірніше значення має бути між поганим і добрим")
    if target <= lo:
        return 1.0
    if target > hi:
        return 0.0
    if target <= likely:
        return 1 - (target - lo) ** 2 / ((hi - lo) * (likely - lo))
    return (hi - target) ** 2 / ((hi - lo) * (hi - likely))


def simulate(estimates: Mapping[str, tuple[float, float, float]], balance_of, runs: int | None = None) -> dict:
    """Тисячі сценаріїв: кожне число з трикутного розподілу (погано, найімовірніше, добре), зерно фіксоване.

    balance_of(числа) → найнижчий залишок грошей за період.
    """
    n = runs or param("scenarios", "runs")
    rng = np.random.default_rng(param("scenarios", "seed"))
    draws = {}
    for k, (a, m, b) in estimates.items():
        lo, hi = min(a, b), max(a, b)
        if not lo <= m <= hi:
            raise ValueError(f"{k}: найімовірніше значення має бути між поганим і добрим")
        draws[k] = np.full(n, m, dtype=float) if lo == hi else rng.triangular(lo, m, hi, n)
    lows = np.array([balance_of({k: float(v[i]) for k, v in draws.items()}) for i in range(n)])
    return {"runs": n, "out_of_money": float((lows < 0).mean()), "p10": float(np.percentile(lows, 10)),
            "p50": float(np.percentile(lows, 50)), "p90": float(np.percentile(lows, 90))}
