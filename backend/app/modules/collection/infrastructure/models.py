from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class ItemRow(Base):
    """Річ колекції: одна картка від ідеї до рішення про партію."""

    __tablename__ = "collection_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10), default="base")   # base | statement | trial | extra
    ours: Mapped[str] = mapped_column(Text, default="")             # чому річ є без потреби людей: «наше рішення»
    card: Mapped[dict] = mapped_column(JSON, default=dict)          # слова: для чого, посадка, матеріал, догляд…
    numbers: Mapped[dict] = mapped_column(JSON, default=dict)       # кількість, кольори, ціни, розміри
    rounds: Mapped[list] = mapped_column(JSON, default=list)        # кола правок: [{what, spent, at}]
    worn: Mapped[list] = mapped_column(JSON, default=list)          # носіння: [{who, audience, days, note}]
    demand: Mapped[dict] = mapped_column(JSON, default=dict)        # попит: поріг, побачили, вподобали, записались, замовили
    verdict: Mapped[str] = mapped_column(String(10), default="")    # batch | rework | drop
    after: Mapped[str] = mapped_column(String(10), default="")      # після продажів: keep | rework | drop
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ItemTestRow(Base):
    """Тест зразка. Поріг пишуть до результату, час запису порога зберігається."""

    __tablename__ = "item_tests"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    item_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(160))
    must: Mapped[bool] = mapped_column(Boolean, default=False)
    threshold: Mapped[str] = mapped_column(Text, default="")
    threshold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    result: Mapped[str] = mapped_column(Text, default="")
    passed: Mapped[bool | None] = mapped_column(Boolean, default=None)
    result_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    changed: Mapped[dict] = mapped_column(JSON, default=dict)       # поріг змінили після результату: {was, why, at}


class ImageRow(Base):
    __tablename__ = "images"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    item_id: Mapped[int | None] = mapped_column(Integer, default=None)
    kind: Mapped[str] = mapped_column(String(10), default="mood")   # mood | sketch
    caption: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(120), default="")    # чий це образ: бренд, фільм, місце
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    user_id: Mapped[int | None] = mapped_column(Integer, default=None)
    media: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NeedLinkRow(Base):
    """Потреба — цінність — річ і сила зв'язку 0, 1, 3 або 9."""

    __tablename__ = "need_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    item_id: Mapped[int] = mapped_column(Integer, index=True)
    need: Mapped[str] = mapped_column(Text)                         # твердження висновку: ключ сигналу міняється після нового розбору
    value: Mapped[str] = mapped_column(String(120), default="")
    strength: Mapped[int] = mapped_column(Integer, default=0)


class SnapshotRow(Base):
    """Знімок продажів на дату. Без імен і телефонів."""

    __tablename__ = "sales_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    day: Mapped[str] = mapped_column(String(10))
    season_weeks: Mapped[float | None] = mapped_column(default=None)
    buyers: Mapped[int | None] = mapped_column(Integer, default=None)
    repeat: Mapped[int | None] = mapped_column(Integer, default=None)
    asked_for: Mapped[str] = mapped_column(Text, default="")        # що питали, а в нас не було
    rows: Mapped[list] = mapped_column(JSON, default=list)          # [{name, item_id, sold, stock, weeks, price, full}]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
