"""Чи може сигнал бути лише помилкою кодувальника.

Якщо модель хибно ставить код частці fp респондентів, то у великій вибірці кілька «прихильників» з'являться
і в теми, якої немає. Поріг s_min — найменше s, для якого P(Bin(N, fp) ≥ s) ≤ α.
Припущення: помилки незалежні. Насправді вони бувають систематичні, тому поріг не замінює перегляду цитат людиною.
"""

from __future__ import annotations

from math import comb

from app.modules.methods.domain.registry import param

FALSE_POSITIVE_RATE: float = param("noise_threshold", "false_positive_rate")
ALPHA: float = param("noise_threshold", "alpha")


def binom_tail(n: int, p: float, k: int) -> float:
    """P(X ≥ k) для X ~ Bin(n, p)."""
    return 1 - sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k))


def min_supporters(n: int, fp: float = FALSE_POSITIVE_RATE, alpha: float = ALPHA) -> int:
    if n < 0 or not 0 <= fp < 1:
        raise ValueError("Потрібно n ≥ 0 і 0 ≤ fp < 1")
    s = 1
    while s <= n and binom_tail(n, fp, s) > alpha:
        s += 1
    return s


def paired_p_value(only_a: int, only_b: int) -> float:
    """Точний тест Макнемара: чи справді тему A згадують частіше за тему B ті самі люди."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    return min(1.0, 2 * binom_tail(n, 0.5, max(only_a, only_b)))
