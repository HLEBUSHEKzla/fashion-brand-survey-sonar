from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class SignalRow(Base):
    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    key: Mapped[str] = mapped_column(String(20))
    theme_key: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    claim: Mapped[str] = mapped_column(Text)
    level: Mapped[int] = mapped_column(Integer)
    level_label: Mapped[str] = mapped_column(String(40))
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    n_respondents: Mapped[int] = mapped_column(Integer, default=0)
    source_types: Mapped[list] = mapped_column(JSON, default=list)
    counter_share: Mapped[float] = mapped_column(default=0.0)
    evidence: Mapped[list] = mapped_column(JSON, default=list)          # [{fragment, respondent, quote, source_type, verified}]
    counter_evidence: Mapped[list] = mapped_column(JSON, default=list)
    fragility: Mapped[dict] = mapped_column(JSON, default=dict)
    top_k_fragile: Mapped[bool] = mapped_column(Boolean, default=False)
    nmf_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    skeptic: Mapped[dict] = mapped_column(JSON, default=dict)           # {verdict, questions, alternatives, summary}
    unknowns: Mapped[str] = mapped_column(Text, default="")
    # частка з інтервалом, пріоритет, JTBD, попередній Кано, відповідність ДНК, реакції, друга хвиля, поведінка
    extra: Mapped[dict | None] = mapped_column(JSON, default=dict)
    review: Mapped[dict | None] = mapped_column(JSON, default=dict)  # рішення людини щодо сигналу


class HypothesisCheckRow(Base):
    """Порівняння гіпотез команди з результатом — окремим кроком після сліпого аналізу."""

    __tablename__ = "hypothesis_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    hypothesis_id: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))  # supported | contradicted | not_enough
    signal_keys: Mapped[list] = mapped_column(JSON, default=list)
    explanation: Mapped[str] = mapped_column(Text)
    numbers: Mapped[dict | None] = mapped_column(JSON)  # перевірка критерію за закритими питаннями
