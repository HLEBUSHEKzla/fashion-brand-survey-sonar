from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import CurrentUser, Role, project_access
from app.modules.orchestration.api import decide, decisions, load_demo, reset_from, start, state
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["orchestration"])


class DecisionIn(BaseModel):
    gate: str
    choice: str
    reason: str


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
        return decide(s, project_id, body.gate, body.choice, body.reason, user.id, user.name)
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
