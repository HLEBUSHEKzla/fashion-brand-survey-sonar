from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.survey_plan.api import add_cvi, audit, get_plan, save_plan
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/plan", tags=["survey_plan"])


class CviIn(BaseModel):
    expert: str
    ratings: dict[str, int]


@router.get("")
def read_plan(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return get_plan(s, project_id) or {}


@router.put("")
def put_plan(project_id: int, plan: dict, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    if not isinstance(plan.get("questions"), list):
        raise HTTPException(422, "У плані має бути список questions")
    save_plan(s, project_id, plan)
    return {"ok": True}


@router.get("/audit")
def read_audit(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return audit(s, project_id)


@router.post("/cvi")
def post_cvi(project_id: int, body: CviIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    add_cvi(s, project_id, body.expert.strip() or user.name, body.ratings)
    return audit(s, project_id)["cvi"]
