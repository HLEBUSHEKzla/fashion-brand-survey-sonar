from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class CodebookRow(Base):
    __tablename__ = "codebooks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | approved
    # [{id, name, definition, include, exclude, example, origin}]
    codes: Mapped[list] = mapped_column(JSON, default=list)
    prompt_version: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CodeAssignmentRow(Base):
    __tablename__ = "code_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    fragment_id: Mapped[int] = mapped_column(Integer, index=True)
    fragment_code: Mapped[str] = mapped_column(String(60))
    respondent: Mapped[str] = mapped_column(String(40), index=True)
    source_type: Mapped[str] = mapped_column(String(20))
    code_id: Mapped[str] = mapped_column(String(40), index=True)
    quote: Mapped[str] = mapped_column(Text)
    verbatim: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_source: Mapped[bool] = mapped_column(Boolean, default=True)  # розшифровка звірена з аудіо
    stance: Mapped[str] = mapped_column(String(10), default="for")  # for | against: фрагмент суперечить коду
    coder: Mapped[str] = mapped_column(String(20), default="main")  # main | human
    review: Mapped[str] = mapped_column(String(12), default="")  # accepted | rejected людиною
    confidence: Mapped[float] = mapped_column(Float, default=1.0)  # частка кодувальників, які поставили цей код
    prompted: Mapped[bool | None] = mapped_column(Boolean, default=False)  # гола згода з підказкою в питанні


class GoldCodingRow(Base):
    """Кодування людини наосліп: еталон, з яким порівнюється модель."""

    __tablename__ = "gold_codings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    fragment_code: Mapped[str] = mapped_column(String(60))
    code_ids: Mapped[list] = mapped_column(JSON, default=list)
    user_name: Mapped[str] = mapped_column(String(120), default="")


class CodingNoteRow(Base):
    """Неоднозначні фрагменти і запропоновані нові коди — для людини-рецензента."""

    __tablename__ = "coding_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    fragment_code: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(20))  # ambiguous | new_code | rejected_quote
    note: Mapped[str] = mapped_column(Text)


class ReliabilityRunRow(Base):
    __tablename__ = "reliability_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    n_fragments: Mapped[int] = mapped_column(Integer)
    alpha: Mapped[float] = mapped_column(Float)
    per_code: Mapped[dict] = mapped_column(JSON, default=dict)  # code_id → {kappa, band, recode}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
