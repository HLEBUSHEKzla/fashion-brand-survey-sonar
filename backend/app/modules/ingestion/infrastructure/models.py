from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base, utcnow


class RespondentRow(Base):
    __tablename__ = "respondents"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    code: Mapped[str] = mapped_column(String(40))            # F01, I03, T02
    source_type: Mapped[str] = mapped_column(String(20))     # form | interview | transcript
    source_file: Mapped[str] = mapped_column(String(200), default="")
    wave: Mapped[int] = mapped_column(Integer, default=1)
    # Метадані розшифровки: сервіс, мітки дикторів → ролі
    service: Mapped[str] = mapped_column(String(80), default="")
    speaker_roles: Mapped[dict] = mapped_column(JSON, default=dict)
    transcript_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    # Закриті відповіді форми (шкали, вибір, ціна) — для кількісних методик і сегментів
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    audience: Mapped[str] = mapped_column(String(12), default="")            # own | strangers | "" — ще не знаємо
    seconds: Mapped[float | None] = mapped_column(Float, default=None)       # скільки людина заповнювала анкету
    versions: Mapped[dict | None] = mapped_column(JSON, default=dict)        # яку версію запитання вона побачила
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ImportRow(Base):
    """Підсумок імпорту файлу. Відповідей неповнолітніх не зберігаємо, лише їхню кількість."""

    __tablename__ = "imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    file: Mapped[str] = mapped_column(String(200))
    people: Mapped[int] = mapped_column(Integer, default=0)
    minors: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FragmentRow(Base):
    """Знеособлений фрагмент: відповідь на питання форми або репліка в інтерв'ю."""

    __tablename__ = "fragments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    respondent_id: Mapped[int] = mapped_column(ForeignKey("respondents.id"), index=True)
    code: Mapped[str] = mapped_column(String(60), index=True)   # F01-Q3, I02-07
    source_type: Mapped[str] = mapped_column(String(20))
    question_id: Mapped[str | None] = mapped_column(String(20))
    speaker_label: Mapped[str] = mapped_column(String(60), default="")
    speaker_role: Mapped[str] = mapped_column(String(20), default="respondent")
    context: Mapped[str] = mapped_column(Text, default="")      # питання інтерв'юера перед реплікою
    text: Mapped[str] = mapped_column(Text)
    start: Mapped[float | None] = mapped_column(Float)
    end: Mapped[float | None] = mapped_column(Float)
    low_confidence: Mapped[list] = mapped_column(JSON, default=list)
    order: Mapped[int] = mapped_column(Integer, default=0)
