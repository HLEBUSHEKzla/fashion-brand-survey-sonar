"""А12. Семантичний диференціал: відстань D Осгуда.

Джерело: Osgood, Suci, Tannenbaum, 1957
(https://en.wikipedia.org/wiki/Semantic_differential).

D = sqrt(Σ (x_i − y_i)^2). Порівнювати можна лише профілі на однаковому
наборі пар прикметників і однаковій шкалі.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import sqrt

Profile = Mapping[str, float]


def mean_profile(ratings: Sequence[Profile]) -> dict[str, float]:
    """Середній профіль за оцінками респондентів (пара прикметників → оцінка)."""
    if not ratings:
        raise ValueError("Немає оцінок для профілю")
    pairs = set(ratings[0])
    for r in ratings[1:]:
        if set(r) != pairs:
            raise ValueError("Респонденти оцінили різні набори пар")
    return {p: sum(r[p] for r in ratings) / len(ratings) for p in ratings[0]}


def osgood_d(x: Profile | Sequence[float], y: Profile | Sequence[float]) -> float:
    """D Осгуда між двома профілями (словники за парами або списки однакової довжини)."""
    if isinstance(x, Mapping) != isinstance(y, Mapping):
        raise ValueError("Обидва профілі мають бути одного виду: словники або списки")
    if isinstance(x, Mapping):
        if set(x) != set(y):  # type: ignore[arg-type]
            raise ValueError("Профілі мають різні набори пар прикметників")
        return sqrt(sum((x[k] - y[k]) ** 2 for k in x))  # type: ignore[index]
    if len(x) != len(y):
        raise ValueError("Профілі мають різну довжину")
    return sqrt(sum((a - b) ** 2 for a, b in zip(x, y)))


def rank_by_distance(target: Profile, candidates: Mapping[str, Profile]) -> list[tuple[str, float]]:
    """Мудборди за зростанням відстані до цільового профілю ДНК бренду."""
    return sorted(
        ((name, osgood_d(profile, target)) for name, profile in candidates.items()),
        key=lambda r: (r[1], r[0]),
    )
