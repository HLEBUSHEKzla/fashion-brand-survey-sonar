"""Публічний фасад prioritization."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.prioritization.application.closed import closed_digest, closed_summary, group_contrasts, planned_split
from app.modules.prioritization.application.commands import (
    apply_skeptic,
    apply_wave2,
    build_signals,
    compare_hypotheses,
    enrich_signals,
    find_refutations,
    record_behavior,
    review_signal,
)
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow

__all__ = ["planned_split", "group_contrasts", "closed_digest", "closed_summary", "quotes_of", "build_signals", "compare_hypotheses", "find_refutations", "enrich_signals", "apply_skeptic", "apply_wave2",
           "record_behavior", "review_signal", "signal_rows", "signals"]


def signal_rows(s: Session, project_id: int, min_level: int = 1, include_rejected: bool = False) -> list[SignalRow]:
    """Відхилені людиною сигнали далі по конвеєру не йдуть."""
    q = select(SignalRow).where(SignalRow.project_id == project_id, SignalRow.level >= min_level)
    rows = [x for x in s.scalars(q) if include_rejected or (x.review or {}).get("status") != "rejected"]
    return sorted(rows, key=lambda x: (-x.level, -x.n_respondents))


def _out(x: SignalRow) -> dict:
    d = {c.name: getattr(x, c.name) for c in SignalRow.__table__.columns if c.name not in ("project_id", "extra")}
    d["review"] = d["review"] or {}
    defaults = {"share": None, "weak_evidence": 0, "sensitivity": None, "confidence": None, "next": None, "agreed": 0, "noise_floor": 3, "counter_check": {"searched": False, "fragments": 0, "respondents": 0, "found": 0}, "top": None, "jtbd": "", "kano_prelim": "unknown", "priority": 0, "priority_formula": "",
                "brand_fit": {"verdict": "unknown", "reason": ""}, "quadrant": "unknown", "reactions": [], "wave2": None, "behavior": None}
    return {**d, **defaults, **{k: v for k, v in (x.extra or {}).items() if k != "people"}}


def quotes_of(rows: list[SignalRow], keys: list[str], per_signal: int = 3) -> dict[str, list[dict]]:
    """Цитати «за» і «проти» з названих сигналів: будь-який подальший висновок показує, звідки він узявся."""
    out: dict[str, list[dict]] = {"for": [], "against": []}
    for x in rows:
        if x.key in keys:
            for name, src in (("for", x.evidence), ("against", x.counter_evidence)):
                people = set()
                for e in src:
                    if e["respondent"] not in people and len(people) < per_signal:
                        people.add(e["respondent"])
                        out[name].append({"signal": x.key, "fragment": e["fragment"], "respondent": e["respondent"], "quote": e["quote"]})
    return out


def signals(s: Session, project_id: int) -> dict:
    hyps = s.scalars(select(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))
    rows = signal_rows(s, project_id, include_rejected=True)
    return {
        "signals": [_out(x) for x in rows],
        "hypotheses": [{"id": h.hypothesis_id, "text": h.text, "status": h.status, "signal_keys": h.signal_keys,
                        "explanation": h.explanation, "numbers": h.numbers, **quotes_of(rows, h.signal_keys)} for h in hyps],
        "levels": {"1": "гіпотеза", "2": "сигнал", "3": "підтверджено", "4": "перевірено поведінкою"},
    }
