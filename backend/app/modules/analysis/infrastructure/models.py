from sqlalchemy import JSON, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class ThemeRow(Base):
    __tablename__ = "themes"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    key: Mapped[str] = mapped_column(String(20))           # T1, T2...
    name: Mapped[str] = mapped_column(String(200))
    claim: Mapped[str] = mapped_column(Text)               # що саме стверджує тема
    description: Mapped[str] = mapped_column(Text, default="")
    code_ids: Mapped[list] = mapped_column(JSON, default=list)
    counter_fragment_ids: Mapped[list] = mapped_column(JSON, default=list)
    counter_note: Mapped[str] = mapped_column(Text, default="")
    unknowns: Mapped[str] = mapped_column(Text, default="")
    # перехресна перевірка тематичною моделлю (NMF на TF-IDF)
    nmf_topic: Mapped[int | None] = mapped_column(Integer)
    nmf_overlap: Mapped[float] = mapped_column(Float, default=0.0)
    nmf_words: Mapped[list] = mapped_column(JSON, default=list)
    nmf_threshold: Mapped[float | None] = mapped_column(Float)  # 95-й перцентиль збігу випадкових наборів


class InsightsRow(Base):
    """Глибинний шар: сегменти, драбини, розрив слів і дій, лідери-користувачі, естетика."""

    __tablename__ = "insights"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class SaturationRow(Base):
    __tablename__ = "saturation"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    data: Mapped[dict] = mapped_column(JSON)


class TopicModelRow(Base):
    __tablename__ = "topic_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    topics: Mapped[list] = mapped_column(JSON)  # [{topic, words, fragments}]
