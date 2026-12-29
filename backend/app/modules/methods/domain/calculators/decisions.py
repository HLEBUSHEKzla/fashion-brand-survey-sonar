"""Рішення команди: черга припущень, розрив рангів, оцінка прогнозів, ціна додаткової перевірки."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import ceil, sqrt
from statistics import NormalDist

from app.modules.methods.domain.registry import param


def _z(p: float) -> float:
    return NormalDist().inv_cdf(p)


def assumption_priority(importance: int, level: int) -> int:
    """важливість (1–3) × (4 − рівень доказовості). Порядок перевірки, а не міра істини."""
    if importance not in (1, 2, 3) or level not in (1, 2, 3, 4):
        raise ValueError("Важливість від 1 до 3, рівень доказовості від 1 до 4")
    return importance * (4 - level)


def rank_gap(first: Sequence[str], second: Sequence[str]) -> dict:
    """Нормована відстань Спірмена між двома порядками тих самих пунктів: 0 — однаково, 1 — навпаки."""
    if len(set(first)) != len(first) or set(first) != set(second):
        raise ValueError("Порівнювати можна лише різні порядки тих самих пунктів")
    n = len(first)
    if n < 2:
        return {"gap": 0.0, "sum": 0, "max": 0, "top": []}
    second_rank = {x: i for i, x in enumerate(second)}
    diffs = [(abs(i - second_rank[x]), x) for i, x in enumerate(first)]
    total, worst = sum(d for d, _ in diffs), n * n // 2
    top = [x for d, x in sorted(diffs, key=lambda t: -t[0])[:3] if d]
    return {"gap": total / worst, "sum": total, "max": worst, "top": top}


def _middle_ranks(scores: dict[str, float]) -> dict[str, float]:
    """Місце кожного пункту; однакові оцінки ділять місце порівну."""
    values = list(scores.values())
    return {x: sum(v > y for v in values) + (sum(v == y for v in values) - 1) / 2 for x, y in scores.items()}


def rank_gap_scores(first: dict[str, float], second: dict[str, float]) -> dict:
    """Те саме, коли двоє не вишиковували пункти, а ставили оцінки. Однакові оцінки можливі, тому відстань трохи менша за справжню."""
    if set(first) != set(second):
        raise ValueError("Порівнювати можна лише оцінки тих самих пунктів")
    n = len(first)
    if n < 2:
        return {"gap": 0.0, "sum": 0, "max": 0, "top": []}
    a, b = _middle_ranks(first), _middle_ranks(second)
    diffs = sorted(((abs(a[x] - b[x]), x) for x in first), key=lambda t: -t[0])
    total, worst = sum(d for d, _ in diffs), n * n // 2
    return {"gap": total / worst, "sum": total, "max": worst, "top": [x for d, x in diffs[:3] if d]}


def rank_gap_words(gap: float) -> str:
    return "порядок майже однаковий" if gap < 0.25 else "частково збігається" if gap < 0.6 else "порядок дуже різний"


def two_group_size(p1: float, p2: float) -> int:
    """Скільки людей треба в кожній групі, щоб помітити різницю двох часток (Fleiss, 2003)."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("Частки мають бути різними і між 0 та 1")
    a, b = _z(1 - param("two_groups", "alpha") / 2), _z(param("two_groups", "power"))
    mean = (p1 + p2) / 2
    top = a * sqrt(2 * mean * (1 - mean)) + b * sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return ceil((top / (p1 - p2)) ** 2)


def brier(forecasts: Sequence[tuple[float, bool]]) -> float | None:
    """Середнє (ймовірність − що сталося)². До min_forecasts прогнозів середнє не показуємо: зарано."""
    if any(not 0 <= p <= 1 for p, _ in forecasts):
        raise ValueError("Ймовірність має бути від 0 до 1")
    return sum((p - float(x)) ** 2 for p, x in forecasts) / len(forecasts) if forecasts else None


def check_price_limit(p: float, gain: float, loss: float) -> float:
    """Верхня межа ціни ще однієї перевірки (цінність досконалої інформації)."""
    if not 0 <= p <= 1 or gain < 0 or loss < 0:
        raise ValueError("Ймовірність від 0 до 1, виграш і втрата не від'ємні")
    return p * gain - max(0.0, p * gain - (1 - p) * loss)


def equal_weights(scores: Mapping[str, Mapping[str, float]]) -> dict:
    """Сума балів із рівними вагами і перевірка: чи зміниться переможець без одного критерію."""
    if not scores:
        return {"totals": {}, "winner": None, "shaky": False, "without": {}}
    criteria = sorted({c for v in scores.values() for c in v})
    if any(set(v) != set(criteria) for v in scores.values()):
        raise ValueError("Кожен варіант має бути оцінений за всіма критеріями")

    def leader(used: list[str]) -> set[str]:
        totals = {k: sum(v[c] for c in used) for k, v in scores.items()}
        best = max(totals.values())
        return {k for k, t in totals.items() if t == best}

    totals = {k: sum(v.values()) for k, v in scores.items()}
    top = leader(criteria)
    without = {c: sorted(leader([x for x in criteria if x != c])) for c in criteria} if len(criteria) > 1 else {}
    return {"totals": totals, "winner": min(top) if len(top) == 1 else None, "tie": sorted(top) if len(top) > 1 else [],
            "shaky": len(top) > 1 or any(set(w) != top for w in without.values()), "without": without}
