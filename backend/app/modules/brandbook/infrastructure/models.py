from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class NameRow(Base):
    """Варіант назви: хто вигадав, що перевірили, що почули люди."""

    __tablename__ = "brand_names"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(80))
    meaning: Mapped[str] = mapped_column(Text, default="")
    authors: Mapped[list] = mapped_column(JSON, default=list)       # user_id, якщо збіглося — кілька
    status: Mapped[str] = mapped_column(String(10), default="idea")  # idea | out | final | main | spare
    checks: Mapped[dict] = mapped_column(JSON, default=dict)         # вид → {result, note, classes, at}
    heard: Mapped[list] = mapped_column(JSON, default=list)          # [{"who", "words": [...]}], люди не знають задуму
    scores: Mapped[dict] = mapped_column(JSON, default=dict)         # user_id → {критерій: 1..5}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PlatformRow(Base):
    """Версії платформи. Нова не стирає старої."""

    __tablename__ = "brand_platforms"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DraftRow(Base):
    """Те, що зібрала модель і перевірив код: портрети зі шляхом клієнта, варіанти «чому саме ми», перевірені тексти."""

    __tablename__ = "brand_drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(20))                    # people | propositions | check
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
