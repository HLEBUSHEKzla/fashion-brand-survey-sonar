"""Чи відрізняються відповіді двох груп: точний тест Фішера і поправка на багато порівнянь.

Точний тест годиться для малих вибірок, бо рахує ймовірність таблиці напряму, без наближень
(Fisher, 1922). Коли порівнянь десятки, частина «різниць» виникає випадково. Поправка Бенджаміні —
Гохберга (1995) утримує очікувану частку таких хибних знахідок.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import comb


def fisher_exact(k1: int, n1: int, k2: int, n2: int) -> float:
    """Двобічне p для k1 з n1 проти k2 з n2."""
    if not (0 <= k1 <= n1 and 0 <= k2 <= n2):
        raise ValueError("кількість не може перевищувати розмір групи")
    k, total = k1 + k2, comb(n1 + n2, k1 + k2)
    probs = [comb(n1, i) * comb(n2, k - i) for i in range(max(0, k - n2), min(n1, k) + 1)]
    seen = comb(n1, k1) * comb(n2, k2)
    return min(1.0, sum(p for p in probs if p <= seen) / total)  # цілі числа, тож без похибки округлення


def benjamini_hochberg(ps: Sequence[float]) -> list[float]:
    """Скориговані значення q у тому самому порядку."""
    order = sorted(range(len(ps)), key=lambda i: ps[i], reverse=True)
    q, best = [1.0] * len(ps), 1.0
    for rank, i in zip(range(len(ps), 0, -1), order):
        best = min(best, ps[i] * len(ps) / rank)
        q[i] = best
    return q
