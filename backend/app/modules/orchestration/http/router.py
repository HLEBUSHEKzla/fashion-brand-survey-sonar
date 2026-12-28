from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import CurrentUser, Role, project_access
from app.modules.orchestration.api import decide, decisions, estimate, load_demo, reset_from, save_outcome, start, state
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["orchestration"])


class DecisionIn(BaseModel):
    gate: str
    choice: str
    reason: str
    own_opinion: str = ""


class OutcomeIn(BaseModel):
    outcome: str


class ResetIn(BaseModel):
    stage: str


@router.get("/pipeline")
def get_pipeline(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return state(s, project_id)


@router.post("/pipeline/run")
def run_pipeline(project_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    started = start(project_id)
    return {"started": started, **state(s, project_id)}


@router.post("/pipeline/reset")
def reset_pipeline(project_id: int, body: ResetIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        reset_from(s, project_id, body.stage)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return state(s, project_id)


@router.post("/decisions")
def post_decision(project_id: int, body: DecisionIn, user: CurrentUser = Depends(project_access(Role.ANALYST)),
                  s: Session = Depends(get_session)):
    try:
        return decide(s, project_id, body.gate, body.choice, body.reason, user.id, user.name, body.own_opinion)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/decisions")
def get_decisions(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return decisions(s, project_id)


@router.post("/demo")
def post_demo(project_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return load_demo(s, project_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc))


@router.get("/pipeline/estimate")
def get_estimate(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return estimate(s, project_id)


@router.patch("/decisions/{decision_id}/outcome")
def patch_outcome(project_id: int, decision_id: int, body: OutcomeIn, user=Depends(project_access(Role.ANALYST)),
                  s: Session = Depends(get_session)):
    try:
        save_outcome(s, project_id, decision_id, body.outcome)
    except KeyError:
        raise HTTPException(404, "Рішення не знайдено")
    return decisions(s, project_id)
