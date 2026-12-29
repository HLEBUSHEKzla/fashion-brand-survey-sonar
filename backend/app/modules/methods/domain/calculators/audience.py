"""Хто з опитаних «наші»: належність за ознаками, стійкість до вибору ознак, скільки людей треба, щоб продати партію."""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.modules.methods.domain.calculators.proportion import wilson_interval
from app.modules.methods.domain.registry import param

CORE, NEAR, OTHER, UNKNOWN = "core", "near", "other", "unknown"


def membership(marks: Sequence[bool | None], must: Sequence[bool]) -> tuple[str, float | None]:
    """Наскільки людина схожа на описану: частка ознак, що збіглися. None означає «не відповіла», це не «ні».

    Обов'язкова ознака не збіглася — людина інша, хоч би скільки збіглося решти.
    """
    if len(marks) != len(must) or not marks:
        raise ValueError("Кожна ознака має бути або обов'язковою, або бажаною")
    known = [m for m in marks if m is not None]
    fit = sum(known) / len(known) if known else None
    if any(req and m is False for m, req in zip(marks, must)):
        return OTHER, fit
    if fit is None or any(req and m is None for m, req in zip(marks, must)):
        return UNKNOWN, fit
    if fit == 1 and len(known) == len(marks):
        return CORE, fit
    return (NEAR if fit >= param("audience_fit", "near") else OTHER), fit


def people_to_reach(units: float, did: int, seen: int) -> dict:
    """Скільки людей мають побачити пропозицію, щоб купили `units`. Межі беруться з інтервалу Вілсона для частки покупців."""
    if units <= 0 or seen <= 0 or not 0 <= did <= seen:
        raise ValueError("Потрібні кількість речей і перевірка, яку хтось побачив")
    low, high = wilson_interval(did, seen)
    return {"from": math.ceil(units / high), "likely": math.ceil(units / (did / seen)) if did else None,
            "to": math.ceil(units / low) if did and low > 0 else None}


def side_of(wanted: bool, heard: bool) -> str:
    """Чиє це бажання: спільне, лише людей, лише ваше або нічиє."""
    return "both" if wanted and heard else "people" if heard else "founders" if wanted else "nobody"
