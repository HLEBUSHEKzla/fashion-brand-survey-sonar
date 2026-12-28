"""Бутстреп по респондентах: перцентильний довірчий інтервал."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np


def bootstrap_ci(
    n: int,
    statistic: Callable[[np.ndarray], float],
    n_boot: int = 2000,
    seed: int = 42,
    ci: float = 0.95,
) -> tuple[float, float]:
    """Перцентильний CI: `statistic` отримує масив індексів респондентів вибірки."""
    if n == 0:
        raise ValueError("Порожня вибірка для бутстрепу")
    rng = np.random.default_rng(seed)
    values = np.array([statistic(rng.integers(0, n, size=n)) for _ in range(n_boot)])
    alpha = (1 - ci) / 2
    low, high = np.quantile(values, [alpha, 1 - alpha])
    return float(low), float(high)
