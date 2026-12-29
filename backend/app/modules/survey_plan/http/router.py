from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.survey_plan.api import (
    add_cvi,
    add_plan_check,
    audit,
    checks,
    draft_plan,
    get_plan,
    plan_version,
    plan_versions,
    resolve_finding,
    restore_version,
    run_audit,
    save_plan,
    set_question_version,
)
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/plan", tags=["survey_plan"])


class VersionIn(BaseModel):
    text_b: str = ""


class CviIn(BaseModel):
    expert: str
    ratings: dict[str, int]


class FindingPatch(BaseModel):
    status: str
    reason: str = ""
    new_text: str | None = None


@router.get("")
def read_plan(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return get_plan(s, project_id) or {}


@router.put("")
def put_plan(project_id: int, plan: dict, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    qs = plan.get("questions")
    if not isinstance(qs, list) or not all(isinstance(q, dict) and q.get("id") and q.get("text") for q in qs):
        raise HTTPException(422, "У кожного питання має бути id і text")
    if len({q["id"] for q in qs}) != len(qs):
        raise HTTPException(422, "Ідентифікатори питань повторюються")
    save_plan(s, project_id, plan, user.name)
    return {"ok": True}


@router.get("/checks")
def read_checks(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return checks(s, project_id)


@router.post("/draft")
def post_draft(project_id: int, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    try:
        draft_plan(s, project_id, user.name)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return checks(s, project_id)


@router.post("/checks/{kind}")
def post_check(project_id: int, kind: str, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    try:
        add_plan_check(s, project_id, kind, user.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return checks(s, project_id)


@router.put("/questions/{question_id}/version")
def put_version(project_id: int, question_id: str, body: VersionIn, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    """Друге формулювання: половина людей бачить одне, половина інше."""
    try:
        return set_question_version(s, project_id, question_id, body.text_b, user.name)
    except KeyError:
        raise HTTPException(404, "Такого запитання в анкеті немає")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/audit")
def read_audit(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return audit(s, project_id)


@router.post("/cvi")
def post_cvi(project_id: int, body: CviIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    add_cvi(s, project_id, body.expert.strip() or user.name, body.ratings)
    return audit(s, project_id)["cvi"]


@router.post("/audit/run")
def post_audit(project_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        run_audit(s, project_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return audit(s, project_id)


@router.patch("/audit/{finding_id}")
def patch_finding(project_id: int, finding_id: int, body: FindingPatch, user=Depends(project_access(Role.ANALYST)),
                  s: Session = Depends(get_session)):
    try:
        resolve_finding(s, project_id, finding_id, body.status, body.reason, body.new_text, user.name)
    except KeyError:
        raise HTTPException(404, "Зауваження не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return audit(s, project_id)


@router.get("/versions")
def get_versions(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return plan_versions(s, project_id)


@router.get("/versions/{version}")
def get_version(project_id: int, version: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    plan = plan_version(s, project_id, version)
    if plan is None:
        raise HTTPException(404, "Версію не знайдено")
    return plan


@router.post("/versions/{version}/restore")
def post_restore(project_id: int, version: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        restore_version(s, project_id, version, user.name)
    except KeyError:
        raise HTTPException(404, "Версію не знайдено")
    return get_plan(s, project_id)
