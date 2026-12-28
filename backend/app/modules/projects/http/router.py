from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.api import CurrentUser, Role, current_user, grant, project_access, project_ids_of, role_in
from app.modules.projects.api import create_project, set_brand
from app.modules.projects.infrastructure.models import ProjectRow
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str
    description: str = ""


class BrandIn(BaseModel):
    brand_dna: str
    research_goals: str = ""


def _out(p: ProjectRow, role: str | None = None) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description, "brand_dna": p.brand_dna,
            "research_goals": p.research_goals, "role": role, "created_at": p.created_at.isoformat()}


@router.get("")
def list_projects(user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)):
    ids = project_ids_of(s, user.id)
    rows = s.scalars(select(ProjectRow).where(ProjectRow.id.in_(ids)).order_by(ProjectRow.id)) if ids else []
    return [_out(p, role_in(s, user.id, p.id).value) for p in rows]


@router.post("")
def new_project(body: ProjectIn, user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)):
    p = create_project(s, body.name, body.description)
    grant(s, user.id, p.id, Role.OWNER)
    return _out(p, Role.OWNER.value)


@router.get("/{project_id}")
def get_project(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return _out(s.get(ProjectRow, project_id), role_in(s, user.id, project_id).value)


@router.put("/{project_id}/brand")
def put_brand(project_id: int, body: BrandIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    set_brand(s, project_id, body.brand_dna, body.research_goals)
    return {"ok": True}
