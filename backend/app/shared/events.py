"""Внутрішня шина доменних подій (Observer) з таблицею outbox.

Подія спершу пишеться в outbox у тій самій сесії, потім доставляється підписникам.
Якщо обробник впав, подія лишається недоставленою і її видно в БД.
"""
import logging
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.shared.db import Base, utcnow

log = logging.getLogger("sonar.events")
_handlers: dict[str, list[Callable[[dict], None]]] = defaultdict(list)


class ActionRefused(Exception):
    """Підписник не дозволяє дію. На відміну від збою, така відповідь доходить до того, хто публікував."""


class OutboxRow(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def subscribe(name: str, handler: Callable[[dict], None]) -> None:
    _handlers[name].append(handler)


def publish(s: Session, name: str, payload: dict) -> None:
    row = OutboxRow(name=name, payload=payload)
    s.add(row)
    s.commit()
    try:
        for h in _handlers.get(name, []):
            h(payload)
        row.delivered = True
        s.commit()
    except ActionRefused:
        raise
    except Exception:  # подія лишається в outbox недоставленою
        log.exception("Обробник події %s впав", name)


_answering: dict[str, list[Callable[[Session, dict], dict | None]]] = defaultdict(list)


def answer(name: str, handler: Callable[[Session, dict], dict | None]) -> None:
    """Підписує модуль відповідати на запит. Той, хто питає, не знає, хто саме відповість."""
    _answering[name].append(handler)


def collect(s: Session, name: str, payload: dict) -> list[dict]:
    """Збирає відповіді всіх підписників. Збій одного не ховає решту."""
    out = []
    for h in _answering.get(name, []):
        try:
            got = h(s, payload)
        except Exception:
            log.exception("Запит %s: підписник %s не відповів", name, h.__module__)
            s.rollback()
            continue
        if got:
            out.append(got)
    return out
