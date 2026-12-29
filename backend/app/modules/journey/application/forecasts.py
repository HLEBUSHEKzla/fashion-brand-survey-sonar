"""Прогнози й те, що сталося насправді."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application.setup import participants
from app.modules.journey.infrastructure.models import ForecastRow
from app.modules.methods.api import brier
from app.shared.db import utcnow

GROUPS = {None: "без рівня", 1: "поки здогад", 2: "повторюється в людей", 3: "спиратися можна", 4: "перевірено вчинком"}


def add(s: Session, project_id: int, step: int, statement: str, probability: float, user_id: int | None = None, level: int | None = None, about: str = "") -> ForecastRow:
    """Той самий прогноз про той самий предмет замінює попередній, поки факт невідомий."""
    if about:
        old = s.scalar(select(ForecastRow).where(ForecastRow.project_id == project_id, ForecastRow.step == step, ForecastRow.about == about,
                                                 ForecastRow.user_id == user_id, ForecastRow.came_true.is_(None)))
        if old:
            s.delete(old)
    row = ForecastRow(project_id=project_id, step=step, statement=statement.strip(), probability=min(0.99, max(0.01, probability)),
                      user_id=user_id, level=level, about=about)
    s.add(row)
    s.commit()
    return row


def listing(s: Session, project_id: int) -> list[dict]:
    names = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    rows = s.scalars(select(ForecastRow).where(ForecastRow.project_id == project_id).order_by(ForecastRow.step, ForecastRow.id))
    return [{"id": f.id, "step": f.step, "who": names.get(f.user_id, "Сонар"), "user_id": f.user_id, "statement": f.statement, "probability": f.probability,
             "level": f.level, "about": f.about, "came_true": f.came_true, "happened": f.happened, "created_at": f.created_at.isoformat()} for f in rows]


def settle(s: Session, project_id: int, forecast_id: int, came_true: bool | None, happened: str) -> None:
    f = s.get(ForecastRow, forecast_id)
    if f is None or f.project_id != project_id:
        raise KeyError(forecast_id)
    f.came_true, f.happened, f.checked_at = came_true, happened.strip(), utcnow() if came_true is not None else None
    s.commit()


def accuracy(s: Session, project_id: int) -> dict:
    """Чи справджується надійне частіше за сумнівне. Інакше рівні доказовості треба перебудовувати."""
    rows = [f for f in s.scalars(select(ForecastRow).where(ForecastRow.project_id == project_id)) if f.came_true is not None]
    score = lambda xs: brier([(f.probability, f.came_true) for f in xs]) if xs else None  # noqa: E731
    levels = [{"level": lv, "name": GROUPS[lv], "checked": len(xs), "true": sum(f.came_true for f in xs), "brier": score(xs)}
              for lv in GROUPS if (xs := [f for f in rows if f.level == lv])]
    names = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    people = [{"who": names.get(u, "Сонар"), "checked": len(xs), "true": sum(f.came_true for f in xs), "brier": score(xs)}
              for u in {f.user_id for f in rows} if (xs := [f for f in rows if f.user_id == u])]
    weak, strong = [f for f in rows if f.level in (1, 2)], [f for f in rows if (f.level or 0) >= 3]
    rate = lambda xs: sum(f.came_true for f in xs) / len(xs)  # noqa: E731
    verdict = None
    if len(weak) >= 3 and len(strong) >= 3:
        verdict = "надійні висновки справджуються частіше" if rate(strong) > rate(weak) else "надійні висновки справджуються не частіше за сумнівні: правила рівнів треба переглянути"
    return {"checked": len(rows), "brier": score(rows), "levels": levels, "people": people, "verdict": verdict}
