from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class FinanceModelRow(Base):
    """Вхідні числа з точністю й джерелом. Після рішення про гроші версія закривається, далі правлять нову."""

    __tablename__ = "finance_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    closed: Mapped[bool] = mapped_column(Boolean, default=False)
    numbers: Mapped[dict] = mapped_column(JSON, default=dict)    # id → {value, bad, good, precision, source}
    channels: Mapped[list] = mapped_column(JSON, default=list)   # [{name, share, commission, delivery, cod}]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
