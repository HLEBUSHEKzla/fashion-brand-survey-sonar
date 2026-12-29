"""Перевірки вчинком: сходинка, поріг до даних, висновок за кодом."""
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.methods.api import RUNGS, demand_test_size, test_outcome
from app.modules.prioritization.infrastructure.models import BehaviorTestRow, ClashRow, WishRow
from app.shared.db import utcnow

OUTCOMES = {"open": "ще триває", "passed": "пройдено", "failed": "не пройдено", "between": "між порогами", "few": "даних замало"}


def _iso(t: datetime | None) -> str | None:
    return t.isoformat() if t else None


def out(t: BehaviorTestRow) -> dict:
    return {"id": t.id, "claim": t.claim, "rung": t.rung, "rung_label": RUNGS[t.rung], "audience": t.audience, "what": t.what, "p0": t.p0, "p1": t.p1,
            "planned": t.planned, "threshold_at": _iso(t.threshold_at), "seen": t.seen, "did": t.did, "outcome": t.outcome,
            "outcome_label": OUTCOMES[t.outcome], "one_detail": bool(t.one_detail), "note": t.note, "done_at": _iso(t.done_at), "by": t.by}


def tests_of(s: Session, project_id: int, claim: str | None = None) -> list[BehaviorTestRow]:
    q = select(BehaviorTestRow).where(BehaviorTestRow.project_id == project_id)
    return list(s.scalars((q.where(BehaviorTestRow.claim == claim) if claim is not None else q).order_by(BehaviorTestRow.id)))


def plan_test(s: Session, project_id: int, claim: str, rung: int, what: str, p0: float, p1: float | None, planned: int | None,
              audience: str, by: str, one_detail: bool = False) -> BehaviorTestRow:
    if rung not in RUNGS or rung < 3:
        raise ValueError("Вчинок починається з третьої сходинки: показав слід, обрав, зробив крок, заплатив")
    if not claim.strip() or len(what.strip()) < 5:
        raise ValueError("Напишіть, що саме перевіряєте")
    if not 0 < p0 < 1:
        raise ValueError("Поріг — частка людей між 0 і 1")
    if audience not in ("", "own", "strangers"):
        raise ValueError("Люди або знають вас, або ні")
    if p1 is None:
        raise ValueError("Напишіть, на яку частку людей сподіваєтесь: з неї Сонар порахує, скільком це показати")
    if not p0 < p1 < 1:
        raise ValueError("Сподіватися треба на більше, ніж та частка, за якої ви відмовитесь")
    planned = max(planned or 0, demand_test_size(p0, p1))  # більше людей можна, менше ні: на кількох результат нічого не доводить
    t = BehaviorTestRow(project_id=project_id, claim=claim.strip(), rung=rung, what=what.strip(), p0=p0, p1=p1, planned=planned,
                        audience=audience, threshold_at=utcnow(), outcome="open", by=by, one_detail=one_detail)
    s.add(t)
    s.commit()
    return t


def record_result(s: Session, project_id: int, test_id: int, seen: int, did: int, note: str = "") -> BehaviorTestRow:
    """Людина записує, скільки побачили і скільки зробили. «Пройдено» вона не ставить."""
    t = s.get(BehaviorTestRow, test_id)
    if t is None or t.project_id != project_id:
        raise KeyError(test_id)
    if seen < 1:
        raise ValueError("Скільки людей це побачили?")
    res = test_outcome(did, seen, t.p0, t.p1, t.planned)
    notes = [note.strip() or t.note]
    if t.done_at and (t.seen, t.did) != (seen, did):  # виправити можна, а сховати попередній результат ні
        notes.append(f"Було записано {t.did} з {t.seen} ({OUTCOMES[t.outcome]}), виправлено {utcnow():%d.%m.%Y}.")
    t.seen, t.did, t.outcome, t.note, t.done_at = seen, did, res["outcome"], "\n".join(x for x in notes if x), utcnow()
    s.commit()
    return t


def follow_claim(s: Session, project_id: int, old: str, new: str) -> None:
    """Твердження переписали іншими словами. Перевірки, оцінки й суперечності лишаються з ним, інакше провал можна було б стерти формулюванням."""
    for row, field in ((BehaviorTestRow, "claim"), (WishRow, "point"), (ClashRow, "a"), (ClashRow, "b")):
        s.execute(update(row).where(row.project_id == project_id, getattr(row, field) == old).values({field: new}))


def remove_test(s: Session, project_id: int, test_id: int) -> str:
    t = s.get(BehaviorTestRow, test_id)
    if t is None or t.project_id != project_id:
        raise KeyError(test_id)
    if t.done_at:
        raise ValueError("Тест уже має результат. Невдалі перевірки не стираємо, інакше лишаться самі вдалі")
    claim = t.claim
    s.delete(t)
    s.commit()
    return claim
