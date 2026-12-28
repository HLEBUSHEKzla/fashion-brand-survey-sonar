from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.prioritization.api import closed_summary, group_contrasts, planned_split, record_behavior, review_signal, signals
from app.shared.db import get_session, utcnow

router = APIRouter(prefix="/api/projects/{project_id}", tags=["prioritization"])


class SignalReview(BaseModel):
    status: str
    note: str = ""
    title: str | None = None
    claim: str | None = None


class BehaviorIn(BaseModel):
    kind: str
    description: str
    n: int
    passed: bool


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


@router.post("/signals/{signal_id}/behavior")
def post_behavior(project_id: int, signal_id: int, body: BehaviorIn, user=Depends(project_access(Role.ANALYST)),
                  s: Session = Depends(get_session)):
    try:
        record_behavior(s, project_id, signal_id, body.kind, body.description, body.n, body.passed, user.name)
    except KeyError:
        raise HTTPException(404, "Сигнал не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return signals(s, project_id)
