"""Публічний фасад analysis."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.analysis.application.commands import build_themes, cross_check, saturation
from app.modules.analysis.infrastructure.models import SaturationRow, ThemeRow, TopicModelRow

__all__ = ["build_themes", "cross_check", "saturation", "themes", "saturation_data", "theme_rows"]


def theme_rows(s: Session, project_id: int) -> list[ThemeRow]:
    return list(s.scalars(select(ThemeRow).where(ThemeRow.project_id == project_id).order_by(ThemeRow.id)))


def themes(s: Session, project_id: int) -> dict:
    tm = s.scalar(select(TopicModelRow).where(TopicModelRow.project_id == project_id))
    return {
        "themes": [{"key": t.key, "name": t.name, "claim": t.claim, "description": t.description, "code_ids": t.code_ids,
                    "counter_fragment_ids": t.counter_fragment_ids, "counter_note": t.counter_note, "unknowns": t.unknowns,
                    "nmf": {"topic": t.nmf_topic, "overlap": t.nmf_overlap, "words": t.nmf_words,
                            "supported": t.nmf_overlap >= 0.4}} for t in theme_rows(s, project_id)],
        "topic_model": tm.topics if tm else [],
        "note": "Тематична модель (NMF на TF-IDF) — незалежна перехресна перевірка: збіг від 40% фрагментів теми вважається підтримкою.",
    }


def saturation_data(s: Session, project_id: int) -> dict:
    row = s.scalar(select(SaturationRow).where(SaturationRow.project_id == project_id))
    return row.data if row else {}
