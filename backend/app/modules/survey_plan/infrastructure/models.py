from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class SurveyPlanRow(Base):
    """План опитування: цілі, гіпотези, план вибірки, питання (JSON як у demo_data/survey_plan.json)."""

    __tablename__ = "survey_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    plan: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuditFindingRow(Base):
    __tablename__ = "audit_findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(30))       # coverage | wording | depth | sample | order
    severity: Mapped[str] = mapped_column(String(10))   # high | medium | low
    question_id: Mapped[str | None] = mapped_column(String(20))
    goal_id: Mapped[str | None] = mapped_column(String(20))
    problem_code: Mapped[str] = mapped_column(String(40), default="")
    problem: Mapped[str] = mapped_column(Text)
    quote: Mapped[str] = mapped_column(Text, default="")
    suggestion: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(10), default="code")  # code | model
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | accepted | rejected
    resolution: Mapped[str] = mapped_column(Text, default="")


class PlanVersionRow(Base):
    __tablename__ = "plan_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    version: Mapped[int] = mapped_column(Integer)
    plan: Mapped[dict] = mapped_column(JSON)
    author: Mapped[str] = mapped_column(String(120), default="")
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CviRatingRow(Base):
    """Оцінка релевантності питання експертом за шкалою 1–4 (Lynn 1986, Polit і Beck 2006)."""

    __tablename__ = "cvi_ratings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    expert: Mapped[str] = mapped_column(String(80))
    question_id: Mapped[str] = mapped_column(String(20))
    rating: Mapped[int] = mapped_column(Integer)
