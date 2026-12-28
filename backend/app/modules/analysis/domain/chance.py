"""Скільки збігу дає чиста випадковість. Без цього порогу будь-який відсоток виглядає підтвердженням."""
from collections.abc import Sequence

import numpy as np


def overlap_threshold(topics: Sequence[int], size: int, n_perm: int = 2000, seed: int = 42, q: float = 0.95) -> float:
    """95-й перцентиль найбільшої частки однієї теми серед випадкових наборів фрагментів того ж розміру."""
    t = np.asarray(topics)
    if size <= 0 or size > len(t):
        return 1.0
    rng = np.random.default_rng(seed)
    best = [np.bincount(p[p >= 0], minlength=1).max() / size for p in (rng.choice(t, size, replace=False) for _ in range(n_perm))]
    return float(np.quantile(best, q))


def discovery_curve(sets: Sequence[set[str]], n_perm: int = 500, seed: int = 42) -> list[float]:
    """Скільки нових кодів у середньому дає кожна наступна розмова, якщо порядок розмов випадковий."""
    rng = np.random.default_rng(seed)
    total = np.zeros(len(sets))
    for _ in range(n_perm):
        seen: set[str] = set()
        for i, j in enumerate(rng.permutation(len(sets))):
            total[i] += len(sets[j] - seen)
            seen |= sets[j]
    return (total / n_perm).round(2).tolist()
