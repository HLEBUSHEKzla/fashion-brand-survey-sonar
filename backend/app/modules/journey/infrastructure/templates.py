"""Читання шаблонів кроків і пакетів. Новий крок чи запитання додають у YAML, код для цього не міняють."""
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from app.modules.journey.domain.template import Pack, Step

FOLDER = Path(__file__).resolve().parents[1] / "templates"


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@lru_cache
def base_steps() -> tuple[Step, ...]:
    return tuple(sorted((Step.model_validate(_read(p)) for p in FOLDER.glob("step*.yaml")), key=lambda x: x.n))


@lru_cache
def all_packs() -> dict[str, Pack]:
    return {p.id: p for p in (Pack.model_validate(_read(f)) for f in sorted((FOLDER / "packs").glob("*.yaml")))}


@lru_cache
def dependency_names() -> dict[str, str]:
    return _read(FOLDER / "dependencies.yaml")


@lru_cache
def ground_rules() -> dict[str, dict]:
    """Ділянка рішення → за яких даних можна написати «люди сказали» чи «порахували»."""
    return _read(FOLDER / "grounds.yaml")


def category_pack(category: str) -> str | None:
    low = category.lower()
    return next((p.id for p in all_packs().values() if p.kind == "category" and any(m in low for m in p.match)), None)


@lru_cache
def steps_with(packs: tuple[str, ...] = ()) -> dict[int, Step]:
    """Кроки разом із тим, що додають пакети категорії й ситуації."""
    out = {x.n: x.model_copy(deep=True) for x in base_steps()}
    for pack in (all_packs()[i] for i in packs if i in all_packs()):
        for q in pack.questions:
            out[q.step].questions.append(q)
            topic = out[q.step].topic(q.topic)
            topic.questions = [*topic.questions, q.id]
        for h in pack.hints:
            out[h.step].hints.append(h)
    return out


@lru_cache
def _calendar() -> dict:
    return _read(FOLDER / "calendar.yaml")


def sensitive_day(day: date | None) -> str | None:
    """День пам'яті, на який припадає дата."""
    if day is None:
        return None
    known = _calendar()
    if day.month == 11 and day.weekday() == 5 and 22 <= day.day <= 28:
        return known["fourth_saturday_november"]
    return known.get(f"{day:%m-%d}")
