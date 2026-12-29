from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.prioritization.api import (
    add_behavior_test,
    answer_checks,
    assumption_queue,
    behavior_tests,
    closed_summary,
    drop_behavior_test,
    finish_behavior_test,
    group_contrasts,
    links,
    planned_split,
    review_signal,
    set_kind,
    signals,
    style_groups,
)
from app.modules.survey_plan.api import set_importance
from app.shared.db import get_session, utcnow

router = APIRouter(prefix="/api/projects/{project_id}", tags=["prioritization"])


class SignalReview(BaseModel):
    status: str
    note: str = ""
    title: str | None = None
    claim: str | None = None


class KindIn(BaseModel):
    kind: str


class TestIn(BaseModel):
    """Поріг записують тут, до даних. Полів «пройдено» немає навмисно: це рахує код."""

    claim: str
    rung: int
    what: str
    p0: float
    p1: float | None = None
    planned: int | None = None
    audience: str = ""


class ResultIn(BaseModel):
    seen: int
    did: int
    note: str = ""


class ImportanceIn(BaseModel):
    importance: int


def _checked(call):
    try:
        return call()
    except KeyError:
        raise HTTPException(404, "Не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/closed-answers")
def get_closed(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return closed_summary(s, project_id)


@router.get("/closed-answers/contrasts")
def get_contrasts(project_id: int, by: str | None = None, user=Depends(project_access()), s: Session = Depends(get_session)):
    planned = planned_split(s, project_id)
    chosen = by or planned
    data = group_contrasts(s, project_id, chosen or "-")
    return {**data, "split": chosen, "planned": planned}


@router.get("/signals")
def get_signals(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return signals(s, project_id)


@router.patch("/signals/{signal_id}/review")
def patch_signal(project_id: int, signal_id: int, body: SignalReview, user=Depends(project_access(Role.ANALYST)),
                 s: Session = Depends(get_session)):
    try:
        review_signal(s, project_id, signal_id, body.status, body.note, body.title, body.claim, user.name, utcnow().isoformat())
    except KeyError:
        raise HTTPException(404, "Сигнал не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return signals(s, project_id)


@router.put("/signals/{signal_id}/kind")
def put_kind(project_id: int, signal_id: int, body: KindIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    _checked(lambda: set_kind(s, project_id, signal_id, body.kind))
    return signals(s, project_id)


@router.get("/links")
def get_links(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    """Зв'язки між відповідями. Привід придивитися, а не факт."""
    return {**links(s, project_id), "styles": style_groups(s, project_id)}


@router.get("/words")
def get_words(project_id: int, needed: float | None = None, user=Depends(project_access()), s: Session = Depends(get_session)):
    if needed is not None and not 0 < needed <= 1:
        raise HTTPException(422, "Частка покупців має бути між 0 і 1")
    return answer_checks(s, project_id, needed)


@router.get("/assumptions")
def get_assumptions(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return assumption_queue(s, project_id)


@router.put("/assumptions/{hypothesis_id}")
def put_assumption(project_id: int, hypothesis_id: str, body: ImportanceIn, user=Depends(project_access(Role.FOUNDER)),
                   s: Session = Depends(get_session)):
    _checked(lambda: set_importance(s, project_id, hypothesis_id, body.importance))
    return assumption_queue(s, project_id)


@router.get("/behavior-tests")
def get_tests(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return behavior_tests(s, project_id)


@router.post("/behavior-tests")
def post_test(project_id: int, body: TestIn, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    return _checked(lambda: add_behavior_test(s, project_id, **body.model_dump(), by=user.name))


@router.put("/behavior-tests/{test_id}/result")
def put_result(project_id: int, test_id: int, body: ResultIn, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    return _checked(lambda: finish_behavior_test(s, project_id, test_id, body.seen, body.did, body.note))


@router.delete("/behavior-tests/{test_id}")
def delete_test(project_id: int, test_id: int, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    _checked(lambda: drop_behavior_test(s, project_id, test_id))
    return {"ok": True}
