"""А7. Laddering: матриця імплікацій і карта цінностей.

Джерело: Reynolds і Gutman, 1988
(https://is.muni.cz/el/1456/jaro2013/MPH_MVPS/39278324/LadderingTheoy_original.pdf).

Прямий зв'язок — сусідні елементи драбини, непрямий — через проміжні.
Кожен респондент дає не більше одного внеску в зв'язок (проєктне рішення).
Універсального cutoff немає: карта будується при кількох порогах, людина обирає.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass, field

from app.modules.methods.domain.registry import threshold

LEVELS = ("A", "C", "V")
CANDIDATE_CUTOFFS: list[int] = list(threshold("laddering", "candidate_cutoffs"))


@dataclass(frozen=True)
class Ladder:
    """Драбина респондента: елементи від атрибута до цінності, кожен з рівнем A/C/V."""

    respondent_id: Hashable
    elements: Sequence[tuple[str, str]]  # (елемент, рівень)

    def __post_init__(self) -> None:
        for name, level in self.elements:
            if level not in LEVELS:
                raise ValueError(f"Рівень елемента «{name}» має бути A, C або V, отримано {level!r}")


@dataclass
class Link:
    source: str
    target: str
    direct: set[Hashable] = field(default_factory=set)  # респонденти з прямим зв'язком
    indirect: set[Hashable] = field(default_factory=set)

    @property
    def n_direct(self) -> int:
        return len(self.direct)

    @property
    def n_indirect(self) -> int:
        return len(self.indirect - self.direct)

    @property
    def n_total(self) -> int:
        """Скільки різних респондентів мають цей зв'язок прямо чи непрямо."""
        return len(self.direct | self.indirect)


def implication_matrix(ladders: Sequence[Ladder]) -> dict[tuple[str, str], Link]:
    """Матриця імплікацій: (від, до) → прямі й непрямі внески респондентів."""
    matrix: dict[tuple[str, str], Link] = {}
    for ladder in ladders:
        names = [n for n, _ in ladder.elements]
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                if names[i] == names[j]:
                    continue
                key = (names[i], names[j])
                link = matrix.setdefault(key, Link(*key))
                (link.direct if j == i + 1 else link.indirect).add(ladder.respondent_id)
    return matrix


def value_map(
    matrix: dict[tuple[str, str], Link], cutoff: int, count: str = "direct"
) -> list[Link]:
    """Зв'язки карти при порозі: count="direct" або "total" (прямі + непрямі)."""
    if count not in ("direct", "total"):
        raise ValueError("count має бути 'direct' або 'total'")
    value = (lambda l: l.n_direct) if count == "direct" else (lambda l: l.n_total)
    links = [l for l in matrix.values() if value(l) >= cutoff]
    return sorted(links, key=lambda l: (-value(l), l.source, l.target))


def value_maps(
    ladders: Sequence[Ladder], cutoffs: Sequence[int] = CANDIDATE_CUTOFFS, count: str = "direct"
) -> dict[int, list[Link]]:
    """Карти при кількох порогах, щоб людина обрала один і записала вибір у журнал."""
    matrix = implication_matrix(ladders)
    return {c: value_map(matrix, c, count) for c in cutoffs}
