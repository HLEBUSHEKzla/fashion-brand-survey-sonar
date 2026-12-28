"""Критерій гіпотези як формула: показник, порівняння, поріг.

Команда записує в плані, що підтвердить гіпотезу і що спростує, ще до збору даних. Тут цей запис
обчислюється за відповідями на закриті питання. Числа рахує код, тому вердикт однаковий щоразу.

Частки мають інтервал Вілсона. Якщо поріг лежить усередині інтервалу, вердикт позначається як хиткий:
на більшій вибірці він може змінитися. Групи, менші за MIN_GROUP, не порівнюються (проєктне рішення).
"""

from __future__ import annotations

import operator
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from statistics import mean, median

from app.modules.methods.domain.calculators.proportion import wilson_interval

MIN_GROUP = 5
OPS: dict[str, Callable[[float, float], bool]] = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt}

Answers = Sequence[Mapping[str, str]]


@dataclass(frozen=True)
class Value:
    value: float | None
    n: int
    k: int | None = None
    low: float | None = None
    high: float | None = None


def number(v) -> float | None:
    m = re.search(r"\d+(?:[.,]\d+)?", str(v or "").replace(" ", "").replace("\u00a0", ""))
    return float(m.group().replace(",", ".")) if m else None


def chosen(answer: str) -> set[str]:
    """Відповідь на питання з кількома варіантами: Google Forms розділяє їх крапкою з комою або комою."""
    return {x.strip().lower() for x in str(answer).split(";") if x.strip()}


def picks(answer: str, options: Sequence[str]) -> bool:
    got, want = chosen(answer), {o.strip().lower() for o in options}
    if got & want:
        return True
    whole = str(answer).strip().lower()  # варіант сам може містити «;», а роздільником бути кома
    if ";" not in whole and any(re.search(rf"(^|, ?){re.escape(o)}($|,)", whole) for o in want):
        return True
    return False


def subset(rows: Answers, question_id: str | None, options: Sequence[str]) -> list[Mapping[str, str]]:
    return [r for r in rows if picks(r.get(question_id, ""), options)] if question_id else list(rows)


def share(rows: Answers, question_id: str, options: Sequence[str]) -> Value:
    answered = [r[question_id] for r in rows if str(r.get(question_id, "")).strip()]
    k = sum(picks(a, options) for a in answered)
    if not answered:
        return Value(None, 0)
    low, high = wilson_interval(k, len(answered))
    return Value(k / len(answered), len(answered), k, low, high)


def extreme_share(rows: Answers, question_id: str, options: Sequence[str], largest: bool) -> Value:
    """Найчастіший або найрідший із названих варіантів."""
    values = [share(rows, question_id, [o]) for o in options]
    values = [v for v in values if v.value is not None]
    if not values:
        return Value(None, 0)
    return (max if largest else min)(values, key=lambda v: v.value)


def average(rows: Answers, question_id: str, kind: str) -> Value:
    xs = [x for x in (number(r.get(question_id)) for r in rows) if x is not None]
    return Value((mean if kind == "mean" else median)(xs), len(xs)) if xs else Value(None, 0)


def holds(left: Value, op: str, right: Value, factor: float = 1.0) -> bool | None:
    """None: порівнювати нема чого, бо відповідей замало."""
    if left.value is None or right.value is None or op not in OPS or left.n < MIN_GROUP or 0 < right.n < MIN_GROUP:
        return None
    return OPS[op](left.value, right.value * factor)


def shaky(left: Value, right: Value, factor: float = 1.0) -> bool:
    """Поріг лежить усередині інтервалу частки (або інтервали двох часток перетинаються)."""
    if left.low is None or right.value is None:
        return False
    low, high = (right.low, right.high) if right.low is not None else (right.value, right.value)
    return left.low <= high * factor and left.high >= low * factor


def combine(results: Sequence[bool | None], logic: str) -> bool | None:
    """Тризначна логіка Кліні: невідоме лишається невідомим, якщо інші умови його не перекривають."""
    if not results:
        return None
    if logic == "any":
        return True if True in results else None if None in results else False
    return False if False in results else None if None in results else True


def verdict(support: bool | None, refute: bool | None) -> str:
    if support and refute:
        return "conflict"
    if refute:
        return "contradicted"
    if support:
        return "supported"
    return "unknown" if support is None or refute is None else "between"
