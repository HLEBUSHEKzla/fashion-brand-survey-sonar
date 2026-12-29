from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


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
    # Що саме стверджуємо: experience | cause | future. Від цього залежить стеля рівня
    claim_kind: Mapped[str] = mapped_column(String(12), default="")
    kind_by: Mapped[str] = mapped_column(String(12), default="")  # model | person | code


class BehaviorTestRow(Base):
    """Вчинок замість слів. Поріг записують до даних, висновок рахує код."""

    __tablename__ = "behavior_tests"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    claim: Mapped[str] = mapped_column(Text)                           # тест тримається за твердження: після нового аналізу ключі сигналів інші
    rung: Mapped[int] = mapped_column(Integer)                         # сходинка 3–7
    audience: Mapped[str] = mapped_column(String(12), default="")      # own | strangers
    what: Mapped[str] = mapped_column(Text, default="")                # що саме перевіряли
    p0: Mapped[float | None] = mapped_column(Float, default=None)      # поріг невдачі
    p1: Mapped[float | None] = mapped_column(Float, default=None)      # на що сподіваємось
    planned: Mapped[int | None] = mapped_column(Integer, default=None)
    threshold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    seen: Mapped[int | None] = mapped_column(Integer, default=None)
    did: Mapped[int | None] = mapped_column(Integer, default=None)
    outcome: Mapped[str] = mapped_column(String(12), default="open")   # open | passed | failed | between | few
    note: Mapped[str] = mapped_column(Text, default="")
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    by: Mapped[str] = mapped_column(String(120), default="")
    one_detail: Mapped[bool] = mapped_column(Boolean, default=False)   # змінювали лише одну деталь: тільки такий дослід говорить про причину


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


class AudienceChoiceRow(Base):
    """Кого команда вважає своїми: одне або кілька кіл людей. Кожна зміна — новий рядок: видно, скільки разів їх міняли, уже бачачи відповіді."""

    __tablename__ = "audience_choices"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    circles: Mapped[list] = mapped_column(JSON, default=list)          # [{name, signs: [{q, options, must}]}]
    reason: Mapped[str] = mapped_column(Text, default="")
    known: Mapped[list] = mapped_column(JSON, default=list)            # чиї анкети вже були, коли обирали ознаки
    by: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VisionPointRow(Base):
    """Чого хочуть засновники, навіть якщо люди про це не казали."""

    __tablename__ = "vision_points"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    text: Mapped[str] = mapped_column(Text)
    by: Mapped[str] = mapped_column(String(120), default="")


class WishRow(Base):
    """Наскільки це важливо одному засновникові. point — твердження висновку або пункт бачення."""

    __tablename__ = "founder_wishes"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(Integer)
    point: Mapped[str] = mapped_column(Text)
    wish: Mapped[int] = mapped_column(Integer)                         # 0 не наше … 3 без цього бренд не наш


class ClashRow(Base):
    """Два пункти, які, на думку команди, заважають один одному в одній речі."""

    __tablename__ = "point_clashes"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    a: Mapped[str] = mapped_column(Text)
    b: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, default="")
    by: Mapped[str] = mapped_column(String(120), default="")
