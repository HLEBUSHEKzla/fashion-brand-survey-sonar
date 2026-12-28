"""Публічний фасад analysis."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.analysis.application.commands import build_themes, cross_check, saturation
from app.modules.analysis.application.insights import build_insights, insights
from app.modules.coding.api import assignments
from app.modules.analysis.infrastructure.models import SaturationRow, ThemeRow, TopicModelRow, side

__all__ = ["side", "nmf_supported", "build_insights", "insights", "build_themes", "cross_check", "saturation", "themes", "saturation_data", "theme_rows"]


def nmf_supported(t: ThemeRow) -> bool:
    return bool(t.nmf_threshold) and (t.nmf_overlap or 0) > t.nmf_threshold


def _quotes(t: ThemeRow, by_code: dict[str, list]) -> dict:
    """Цитати «за» і «проти» для теми: спершу по одній від кожної людини, щоб голосний респондент не заступив інших."""
    out = {}
    for name, stance in (("evidence", "for"), ("counter_evidence", "against")):
        rows, seen_frag, seen_person = [], set(), set()
        for a in (x for c in [*t.code_ids, *(t.opposing_code_ids or [])] for x in by_code.get(c, []) if side(t, c, x.stance) == stance):
            if a.fragment_code not in seen_frag:
                seen_frag.add(a.fragment_code)
                rows.append((a.respondent in seen_person, a))
                seen_person.add(a.respondent)
        rows.sort(key=lambda r: r[0])
        out[name] = [{"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote, "source_type": a.source_type}
                     for _, a in rows]
        if stance == "for":
            out["n_respondents"] = len(seen_person)
    return out


def theme_rows(s: Session, project_id: int) -> list[ThemeRow]:
    return list(s.scalars(select(ThemeRow).where(ThemeRow.project_id == project_id).order_by(ThemeRow.id)))


def themes(s: Session, project_id: int) -> dict:
    by_code: dict[str, list] = {}
    for a in assignments(s, project_id):
        by_code.setdefault(a.code_id, []).append(a)
    tm = s.scalar(select(TopicModelRow).where(TopicModelRow.project_id == project_id))
    return {
        "themes": [{"key": t.key, "name": t.name, "claim": t.claim, "description": t.description, "code_ids": t.code_ids, "opposing_code_ids": t.opposing_code_ids or [],
                    "counter_fragment_ids": t.counter_fragment_ids, "counter_note": t.counter_note, **_quotes(t, by_code), "unknowns": t.unknowns,
                    "nmf": {"topic": t.nmf_topic, "overlap": t.nmf_overlap, "words": t.nmf_words,
                            "threshold": t.nmf_threshold, "supported": nmf_supported(t)}} for t in theme_rows(s, project_id)],
        "topic_model": tm.topics if tm else [],
        "note": "Тематична модель (NMF на TF-IDF) не бачить кодів. Збіг вважається підтримкою, лише якщо він більший, ніж у 95% випадкових наборів фрагментів того самого розміру.",
    }


def saturation_data(s: Session, project_id: int) -> dict:
    row = s.scalar(select(SaturationRow).where(SaturationRow.project_id == project_id))
    return row.data if row else {}
