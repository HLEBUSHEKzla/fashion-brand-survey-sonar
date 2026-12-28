from sqlalchemy import JSON, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class AlternativeRow(Base):
    __tablename__ = "alternatives"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    key: Mapped[str] = mapped_column(String(10))  # A, B, C
    title: Mapped[str] = mapped_column(String(200))
    segment: Mapped[str] = mapped_column(Text)
    needs: Mapped[list] = mapped_column(JSON, default=list)
    aesthetic: Mapped[str] = mapped_column(Text)
    gives_up: Mapped[str] = mapped_column(Text)
    signal_keys: Mapped[list] = mapped_column(JSON, default=list)
    hypotheses_used: Mapped[list] = mapped_column(JSON, default=list)
    risks: Mapped[list] = mapped_column(JSON, default=list)
    to_validate: Mapped[list] = mapped_column(JSON, default=list)
    counter_arguments: Mapped[list] = mapped_column(JSON, default=list)  # від скептика
    business_card: Mapped[dict] = mapped_column(JSON, default=dict)
