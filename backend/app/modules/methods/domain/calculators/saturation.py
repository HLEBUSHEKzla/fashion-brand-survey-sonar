"""А5. Насичення за Guest, Namey, Chen (2020).

Джерело: https://pmc.ncbi.nlm.nih.gov/articles/PMC7200005

S = |C_серія \\ C_раніше| / |C_база| · 100%.
База — перші `base` інтерв'ю (знаменник фіксований), серія — `run` наступних.
Якщо S > порогу, серія зсувається на одне інтерв'ю вперед.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence, Set
from dataclasses import dataclass, field

from app.modules.methods.domain.registry import param, threshold

BASE: int = param("saturation_guest2020", "base")
RUN: int = param("saturation_guest2020", "run")
NEW_INFO_MAX: float = threshold("saturation_guest2020", "new_info_max")

CAVEAT = "Досягнутий поріг не гарантує насичення (Guest, Namey, Chen, 2020)."


@dataclass(frozen=True)
class SaturationStep:
    run_start: int  # номер першого інтерв'ю серії, від 1
    run_end: int  # номер останнього інтерв'ю серії
    new_codes: int
    new_info: float  # частка від 0 до 1
    label: str  # «6+2»: скільки інтерв'ю до серії + довжина серії


@dataclass(frozen=True)
class SaturationResult:
    base: int
    run: int
    threshold: float
    base_codes: int
    new_per_interview: list[int]
    steps: list[SaturationStep]
    saturation: SaturationStep | None
    caveat: str = field(default=CAVEAT)

    @property
    def reached(self) -> bool:
        return self.saturation is not None

    @property
    def summary(self) -> str:
        pct = f"{self.threshold * 100:g}%"
        if self.saturation is None:
            return f"Поріг ≤ {pct} не досягнуто (база {self.base}, серія {self.run})."
        return f"Поріг ≤ {pct} досягнуто на {self.saturation.label} інтерв'ю."


def new_codes_per_interview(codes: Sequence[Set[Hashable]]) -> list[int]:
    """Скільки кодів кожне інтерв'ю дало вперше (у порядку проведення)."""
    seen: set[Hashable] = set()
    result = []
    for interview in codes:
        fresh = set(interview) - seen
        result.append(len(fresh))
        seen |= fresh
    return result


def guest_saturation(
    interviews: Sequence[int] | Sequence[Set[Hashable]],
    base: int = BASE,
    run: int = RUN,
    new_info_max: float = NEW_INFO_MAX,
) -> SaturationResult:
    """Крок за кроком рахує частку нової інформації і першу точку насичення.

    `interviews` — або кількість нових кодів на кожне інтерв'ю, або множини
    кодів кожного інтерв'ю (тоді нові коди рахуються тут).
    """
    if base < 1 or run < 1:
        raise ValueError("База і серія мають бути ≥ 1")
    items = list(interviews)
    if items and not isinstance(items[0], int):
        new = new_codes_per_interview(items)  # type: ignore[arg-type]
    else:
        new = [int(x) for x in items]  # type: ignore[arg-type]
        if any(x < 0 for x in new):
            raise ValueError("Кількість нових кодів не може бути від'ємною")
    if len(new) < base + run:
        raise ValueError(f"Потрібно щонайменше {base + run} інтерв'ю, є {len(new)}")

    base_codes = sum(new[:base])
    if base_codes == 0:
        raise ValueError("У базових інтерв'ю немає жодного коду")

    steps: list[SaturationStep] = []
    reached: SaturationStep | None = None
    for start in range(base, len(new) - run + 1):  # індекс від 0
        fresh = sum(new[start : start + run])
        share = fresh / base_codes
        step = SaturationStep(start + 1, start + run, fresh, share, f"{start}+{run}")
        steps.append(step)
        if reached is None and share <= new_info_max + 1e-12:  # 2/40 не має «промахнутись»
            reached = step
    return SaturationResult(base, run, new_info_max, base_codes, new, steps, reached)
