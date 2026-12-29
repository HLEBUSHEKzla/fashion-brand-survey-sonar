"""Колекція: набори речей у бюджеті, розміри, кількість, тест попиту, розпродана річ, ABC, поєднання."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from itertools import combinations
from math import ceil, sqrt
from statistics import NormalDist

from app.modules.methods.domain.calculators.proportion import wilson_interval
from app.modules.methods.domain.registry import param

Z = NormalDist().inv_cdf
STRENGTHS = (0, 1, 3, 9)


def best_sets(needs: Mapping[str, float], items: Mapping[str, tuple[float, Mapping[str, int]]], budget: float, top: int = 3) -> list[dict]:
    """Перебирає всі набори в межах бюджету. items: річ → (вартість, {потреба: сила 0/1/3/9})."""
    limit = param("item_sets", "max_items")
    if len(items) > limit:
        raise ValueError(f"Перебір працює до {limit} речей")
    if any(v not in STRENGTHS for _, links in items.values() for v in links.values()):
        raise ValueError("Сила зв'язку: 0, 1, 3 або 9")
    found = []
    names = sorted(items)
    for size in range(1, len(names) + 1):
        for group in combinations(names, size):
            cost = sum(items[i][0] for i in group)
            if cost > budget:
                continue
            best = {n: max(items[i][1].get(n, 0) for i in group) for n in needs}
            found.append({"items": list(group), "cost": cost, "score": sum(w * best[n] for n, w in needs.items()),
                          "uncovered": [n for n in needs if best[n] == 0]})
    # за однакового бала кращий дешевший і коротший набір: зайва річ, що нічого не додає, лише з'їдає гроші
    found.sort(key=lambda r: (-r["score"], r["cost"], len(r["items"])))
    out: list[dict] = []
    for r in found:
        if any(set(o["items"]) < set(r["items"]) and o["score"] >= r["score"] for o in out):
            continue
        out.append(r)
        if len(out) == top:
            break
    return out


def size_shares(named: Mapping[str, int], base: Mapping[str, float], k: int | None = None) -> dict[str, float]:
    """Розподіл розмірів: поки відповідей мало, тримається базової сітки."""
    k = param("size_shares", "k") if k is None else k
    total = sum(named.values())
    norm = sum(base.values())
    if norm <= 0:
        raise ValueError("Базова сітка порожня")
    return {s: (named.get(s, 0) + k * b / norm) / (total + k) for s, b in base.items()}


def batch_quantity(shortage: float, surplus: float, mean: float, sd: float) -> dict | None:
    """Кількість за ціною помилки (задача газетяра). None — формула непридатна."""
    if surplus <= 0 or shortage <= 0:
        return None
    ratio = shortage / (shortage + surplus)
    units = max(0, round(NormalDist(mean, sd).inv_cdf(ratio))) if sd > 0 else round(mean)
    return {"ratio": ratio, "units": units}


def demand_test_size(p0: float, p1: float) -> int:
    """Скільки людей має побачити річ, щоб відрізнити успіх p1 від невдачі p0."""
    if not 0 < p0 < p1 < 1:
        raise ValueError("Поріг невдачі має бути меншим за успіх, обидва між 0 і 1")
    a, b = Z(1 - param("demand_test", "alpha")), Z(param("demand_test", "power"))
    return ceil(((a * sqrt(p0 * (1 - p0)) + b * sqrt(p1 * (1 - p1))) / (p1 - p0)) ** 2)


def test_outcome(did: int, seen: int, p0: float | None, p1: float | None = None, planned: int | None = None) -> dict:
    """Висновок тесту рахує код. Без порога або без запланованої кількості людей — «даних замало»."""
    if seen < 0 or did < 0 or did > seen:
        raise ValueError("Зробити могли лише ті, хто бачив")
    if not p0 or seen == 0:
        return {"outcome": "few", "low": None, "high": None, "planned": planned}
    low, high = wilson_interval(did, seen, Z(1 - param("demand_test", "alpha")))
    need = planned or (demand_test_size(p0, p1) if p1 and p1 > p0 else None)
    out = {"low": low, "high": high, "planned": need, "share": did / seen}
    if need and seen < need:
        return {**out, "outcome": "few"}
    passed, failed = low >= p0, p1 is not None and high < p1
    if p1 is None:
        failed = high < p0
    return {**out, "outcome": "between" if passed and failed else "passed" if passed else "failed" if failed else "few"}


def true_demand(sold: float, weeks_available: float, season_weeks: float) -> float | None:
    """Верхня оцінка попиту на річ, що розпродалася раніше кінця сезону."""
    return sold / weeks_available * season_weeks if weeks_available > 0 else None


def weeks_left(stock: float, sold: float, weeks: float) -> float | None:
    return stock / (sold / weeks) if sold > 0 and weeks > 0 else None


def abc_classes(revenue: Mapping[str, float]) -> dict[str, str] | None:
    """До 80% виторгу — A, до 95% — B, решта C. Менше за min_items позицій — зарано."""
    if len(revenue) < param("abc", "min_items") or sum(revenue.values()) <= 0:
        return None
    total, acc, out = sum(revenue.values()), 0.0, {}
    for k, v in sorted(revenue.items(), key=lambda kv: -kv[1]):
        out[k] = "A" if acc < 0.8 * total else "B" if acc < 0.95 * total else "C"
        acc += v
    return out


def theme_depth(branches: Sequence[tuple[str, str]]) -> dict:
    """Глибина теми: скільки гілок дають справді різні речі. branches: (гілка, вид речі)."""
    kinds = {(b.strip().lower(), t.strip().lower()) for b, t in branches if b.strip()}
    distinct = {t or b for b, t in kinds}
    return {"branches": len({b for b, _ in kinds}), "different_items": len(distinct), "enough": len(distinct) >= param("theme_depth", "min_branches")}


def reference_sameness(sources: Sequence[str]) -> dict:
    """Одноманітність референсів: чи не один бренд стоїть за більшістю зображень."""
    known = [x.strip().lower() for x in sources if x.strip()]
    if not known:
        return {"top": None, "count": 0, "share": 0.0, "same": False}
    top = max(sorted(set(known)), key=known.count)
    n = known.count(top)
    return {"top": top, "count": n, "share": n / len(known), "same": n >= param("reference_sameness", "min_same")}


def random_combination(boxes: Mapping[str, Sequence[str]], seed: int) -> dict[str, str]:
    """Таблиця поєднань Цвіккі: по одному значенню з кожного стовпчика."""
    rng = random.Random(seed)
    return {k: rng.choice(list(v)) for k, v in boxes.items() if v}


def doubts_coverage(doubts: Mapping[str, int], answered: Sequence[str]) -> dict:
    """Скільки сумнівів людей має відповідь у картці товару. doubts: сумнів → скільки людей."""
    left = {d: n for d, n in sorted(doubts.items(), key=lambda kv: -kv[1]) if d not in answered}
    return {"share": 1 - len(left) / len(doubts) if doubts else 1.0, "left": left, "top": next(iter(left), None)}


def bigger_order(units: float, money: float, per_month: float | None, times: float = 5) -> dict:
    """Скільки грошей і тижнів забере партія, у times разів більша. Без потужності цеху тижнів не вгадуємо."""
    if units <= 0 or times <= 0:
        raise ValueError("Партія має бути більшою за нуль")
    return {"times": times, "units": units * times, "money": money * times, "weeks": units * times / per_month * 52 / 12 if per_month else None}
