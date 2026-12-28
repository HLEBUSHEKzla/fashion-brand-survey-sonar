"""Довірчий інтервал частки за Вілсоном.

Джерело: Wilson, 1927 (https://doi.org/10.1080/01621459.1927.10502953);
Brown, Cai, DasGupta, 2001 радять його для малих вибірок замість інтервалу Вальда.
Інтервал описує випадкову похибку і не виправляє зміщення невипадкової вибірки.
"""

from __future__ import annotations

from math import sqrt

Z95 = 1.959963984540054


def wilson_interval(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("Потрібно 0 ≤ k ≤ n і n > 0")
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)
