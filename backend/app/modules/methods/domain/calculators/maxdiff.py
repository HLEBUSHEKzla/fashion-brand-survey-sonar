"""А10. MaxDiff: бал за підрахунком (counts).

Джерела: Louviere, Flynn, Marley, Best-Worst Scaling;
Sawtooth (https://sawtoothsoftware.com/help/discover/analysis/maxdiff/maxdiff-scores).

score = (кількість «найважливіше» − кількість «найменш важливе») / кількість показів.
У шкалі −100..100 — те саме × 100.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class MaxDiffTask:
    """Один набір: які пункти показали, що обрали найважливішим і найменш важливим."""

    shown: Sequence[Hashable]
    best: Hashable
    worst: Hashable

    def __post_init__(self) -> None:
        if self.best not in self.shown or self.worst not in self.shown:
            raise ValueError("Обраний пункт має бути серед показаних")
        if self.best == self.worst:
            raise ValueError("Найкращий і найгірший пункт не можуть збігатися")


@dataclass(frozen=True)
class MaxDiffScore:
    item: Hashable
    shown: int
    best: int
    worst: int
    score: float  # від −1 до 1
    score_100: float  # від −100 до 100
    rank: int


def maxdiff_counts(tasks: Sequence[MaxDiffTask]) -> list[MaxDiffScore]:
    """Бали всіх пунктів, відсортовані від найважливішого (rank 1)."""
    shown: Counter[Hashable] = Counter()
    best: Counter[Hashable] = Counter()
    worst: Counter[Hashable] = Counter()
    for t in tasks:
        shown.update(set(t.shown))
        best[t.best] += 1
        worst[t.worst] += 1
    if not shown:
        raise ValueError("Немає жодного набору MaxDiff")

    rows = []
    for item, n in shown.items():
        s = (best[item] - worst[item]) / n
        rows.append((item, n, best[item], worst[item], s))
    rows.sort(key=lambda r: (-r[4], str(r[0])))
    return [
        MaxDiffScore(item, n, b, w, s, s * 100, rank)
        for rank, (item, n, b, w, s) in enumerate(rows, start=1)
    ]
