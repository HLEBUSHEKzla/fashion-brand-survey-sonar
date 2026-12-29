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
    resettle,
    review_signal,
    set_kind,
)
from app.modules.prioritization.application.behavior import out as test_out
from app.modules.prioritization.application.behavior import plan_test, record_result, remove_test, tests_of
from app.modules.prioritization.application.links import links, style_groups
from app.modules.prioritization.application.ours import choose, circles_of, our_codes, ours, own_and_strangers, then_and_now
from app.modules.prioritization.application.path_facts import assumption_queue, named_sizes
from app.modules.prioritization.application.sides import add_clash, add_vision, clashes, drop_clash, drop_vision, set_wish, sides
from app.modules.prioritization.application.words import answer_checks
from app.modules.prioritization.domain.claims import KIND_LABELS, RUNGS
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow

__all__ = ["planned_split", "group_contrasts", "closed_digest", "closed_summary", "quotes_of", "build_signals", "compare_hypotheses", "find_refutations", "enrich_signals", "apply_skeptic", "apply_wave2",
           "review_signal", "signal_rows", "signals", "set_kind", "resettle", "links", "style_groups", "ours", "own_and_strangers", "then_and_now", "choose", "our_codes", "circles_of", "sides", "set_wish", "add_vision", "drop_vision", "clashes", "add_clash", "drop_clash", "answer_checks", "assumption_queue", "named_sizes",
           "behavior_tests", "add_behavior_test", "finish_behavior_test", "drop_behavior_test"]


def signal_rows(s: Session, project_id: int, min_level: int = 1, include_rejected: bool = False) -> list[SignalRow]:
    """Відхилені людиною сигнали далі по конвеєру не йдуть."""
    q = select(SignalRow).where(SignalRow.project_id == project_id, SignalRow.level >= min_level)
    rows = [x for x in s.scalars(q) if include_rejected or (x.review or {}).get("status") != "rejected"]
    return sorted(rows, key=lambda x: (-x.level, -x.n_respondents))


def behavior_tests(s: Session, project_id: int) -> list[dict]:
    return [test_out(t) for t in tests_of(s, project_id)]


def add_behavior_test(s: Session, project_id: int, claim: str, rung: int, what: str, p0: float, p1: float | None = None,
                      planned: int | None = None, audience: str = "", by: str = "", one_detail: bool = False) -> dict:
    return test_out(plan_test(s, project_id, claim, rung, what, p0, p1, planned, audience, by, one_detail))


def finish_behavior_test(s: Session, project_id: int, test_id: int, seen: int, did: int, note: str = "") -> dict:
    """Записати результат і одразу переглянути рівень висновку, якого він стосується."""
    t = record_result(s, project_id, test_id, seen, did, note)
    resettle(s, project_id, t.claim)
    return test_out(t)


def drop_behavior_test(s: Session, project_id: int, test_id: int) -> None:
    resettle(s, project_id, remove_test(s, project_id, test_id))


def _out(x: SignalRow) -> dict:
    d = {c.name: getattr(x, c.name) for c in SignalRow.__table__.columns if c.name not in ("project_id", "extra")}
    d["review"] = d["review"] or {}
    d["kind_label"] = KIND_LABELS.get(d["claim_kind"], "")
    defaults = {"share": None, "weak_evidence": 0, "sensitivity": None, "confidence": None, "next": None, "agreed": 0, "noise_floor": 3, "counter_check": {"searched": False, "fragments": 0, "respondents": 0, "found": 0}, "top": None, "jtbd": "", "kano_prelim": "unknown", "priority": 0, "priority_formula": "",
                "brand_fit": {"verdict": "unknown", "reason": ""}, "quadrant": "unknown", "reactions": [], "wave2": None, "ceiling": None, "margin": None, "audience": None, "own_only": False}
    extra = {k: v for k, v in (x.extra or {}).items() if k not in ("people", "margins")}
    margins = {int(k): v for k, v in ((x.extra or {}).get("margins") or {}).items()}
    if extra.get("margin") and x.level in margins:
        extra["margin"] = {**extra["margin"], "people": margins[x.level]}
    return {**d, **defaults, **extra}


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
    tests: dict[str, list[dict]] = {}
    for t in behavior_tests(s, project_id):
        tests.setdefault(t["claim"], []).append(t)
    return {
        "signals": [{**_out(x), "tests": tests.get(x.claim, [])} for x in rows],
        "rungs": {str(k): v for k, v in RUNGS.items()}, "kinds": KIND_LABELS,
        "hypotheses": [{"id": h.hypothesis_id, "text": h.text, "status": h.status, "signal_keys": h.signal_keys,
                        "explanation": h.explanation, "numbers": h.numbers, **quotes_of(rows, h.signal_keys)} for h in hyps],
        "levels": {"1": "гіпотеза", "2": "сигнал", "3": "підтверджено", "4": "перевірено поведінкою"},
    }
