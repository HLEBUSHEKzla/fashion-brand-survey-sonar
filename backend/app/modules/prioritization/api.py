"""Публічний фасад prioritization."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.prioritization.application.commands import build_signals, compare_hypotheses
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow

__all__ = ["build_signals", "compare_hypotheses", "signal_rows", "signals", "save_skeptic"]


def signal_rows(s: Session, project_id: int, min_level: int = 1) -> list[SignalRow]:
    q = select(SignalRow).where(SignalRow.project_id == project_id, SignalRow.level >= min_level)
    return sorted(s.scalars(q), key=lambda x: (-x.level, -x.n_respondents))


def save_skeptic(s: Session, signal_id: int, verdict: dict) -> None:
    row = s.get(SignalRow, signal_id)
    row.skeptic = verdict
    s.commit()


def signals(s: Session, project_id: int) -> dict:
    hyps = s.scalars(select(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))
    return {
        "signals": [{c.name: getattr(x, c.name) for c in SignalRow.__table__.columns if c.name != "project_id"}
                    for x in signal_rows(s, project_id)],
        "hypotheses": [{"id": h.hypothesis_id, "text": h.text, "status": h.status, "signal_keys": h.signal_keys,
                        "explanation": h.explanation} for h in hyps],
        "levels": {"1": "гіпотеза", "2": "сигнал", "3": "підтверджено", "4": "перевірено поведінкою"},
    }
