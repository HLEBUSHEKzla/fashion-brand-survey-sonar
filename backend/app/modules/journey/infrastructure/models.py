from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class AnswerRow(Base):
    """Відповідь однієї людини. Поки не надіслано, її бачить лише автор."""

    __tablename__ = "journey_answers"
    __table_args__ = (UniqueConstraint("project_id", "question_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    question_id: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, default="")
    value: Mapped[dict | list | None] = mapped_column(JSON, default=None)
    unknown: Mapped[bool] = mapped_column(Boolean, default=False)
    sent: Mapped[bool] = mapped_column(Boolean, default=False)
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    clarify: Mapped[str] = mapped_column(Text, default="")       # одне уточнення Сонара
    clarified: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class MeetingRow(Base):
    __tablename__ = "journey_meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    order: Mapped[list] = mapped_column(JSON, default=list)
    position: Mapped[int] = mapped_column(Integer, default=0)
    views: Mapped[dict] = mapped_column(JSON, default=dict)      # тема → згода, цитати, що помітив лише один
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class DecisionRow(Base):
    """Рішення теми. Стара версія не зникає: з неї складається історія в книзі."""

    __tablename__ = "journey_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    topic_id: Mapped[str] = mapped_column(String(20))
    slot: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(10))             # agreed | check | later
    statement: Mapped[str] = mapped_column(Text, default="")
    option: Mapped[str] = mapped_column(String(20), default="")  # лише для точок рішення
    reason: Mapped[str] = mapped_column(Text, default="")
    ground: Mapped[str] = mapped_column(String(20), default="we_decided")
    refs: Mapped[list] = mapped_column(JSON, default=list)
    objections: Mapped[list] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    current: Mapped[bool] = mapped_column(Boolean, default=True)
    stale: Mapped[list] = mapped_column(JSON, default=list)      # що змінилося після цього рішення
    decided_by: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DismissedHintRow(Base):
    __tablename__ = "journey_hints"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    code: Mapped[str] = mapped_column(String(20))
    basis: Mapped[str] = mapped_column(String(64))               # відбиток даних, на яких вона трималася
    facts: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FindingRow(Base):
    """Що помітила модель. Показуємо, доки цитата ще є в матеріалах кроку."""

    __tablename__ = "journey_findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(20))
    quote: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CheckRunRow(Base):
    """Коли модель востаннє читала крок і на яких саме матеріалах: удруге за те саме не платимо."""

    __tablename__ = "journey_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    basis: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SheetRow(Base):
    """Проста таблиця кроку: цінності, правила, межі, виробники. Поля описує шаблон."""

    __tablename__ = "journey_sheets"
    __table_args__ = (UniqueConstraint("project_id", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    key: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict | list] = mapped_column(JSON, default=dict)
    updated_by: Mapped[int | None] = mapped_column(Integer, default=None)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ForecastRow(Base):
    __tablename__ = "forecasts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    step: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int | None] = mapped_column(Integer, default=None)
    statement: Mapped[str] = mapped_column(Text)
    probability: Mapped[float] = mapped_column(Float, default=0.5)
    level: Mapped[int | None] = mapped_column(Integer, default=None)   # рівень доказовості, на який спирався прогноз
    about: Mapped[str] = mapped_column(String(80), default="")         # висновок, річ або сценарій
    came_true: Mapped[bool | None] = mapped_column(Boolean, default=None)
    happened: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
