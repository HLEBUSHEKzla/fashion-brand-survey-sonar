from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.api import CurrentUser, Role, current_user, grant, project_access, project_ids_of, role_in
from app.modules.projects.api import create_project, delete_project, set_brand
from app.modules.projects.infrastructure.models import ProjectRow
from app.shared.db import get_session
from app.shared.events import ActionRefused

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=120)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = Field(default="", max_length=120)


class BrandIn(BaseModel):
    brand_dna: str
    research_goals: str = ""


def _out(p: ProjectRow, role: str | None = None) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description, "category": p.category or "", "brand_dna": p.brand_dna,
            "research_goals": p.research_goals, "role": role, "created_at": p.created_at.isoformat()}


@router.get("")
def list_projects(user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)):
    ids = project_ids_of(s, user.id)
    rows = s.scalars(select(ProjectRow).where(ProjectRow.id.in_(ids)).order_by(ProjectRow.id)) if ids else []
    return [_out(p, role_in(s, user.id, p.id).value) for p in rows]


@router.post("")
def new_project(body: ProjectIn, user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)):
    p = create_project(s, body.name, body.description, body.category)
    grant(s, user.id, p.id, Role.OWNER)
    return _out(p, Role.OWNER.value)


@router.get("/{project_id}")
def get_project(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return _out(s.get(ProjectRow, project_id), role_in(s, user.id, project_id).value)


@router.put("/{project_id}/brand")
def put_brand(project_id: int, body: BrandIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    set_brand(s, project_id, body.brand_dna, body.research_goals)
    return {"ok": True}


@router.patch("/{project_id}")
def patch_project(project_id: int, body: ProjectPatch, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    p = s.get(ProjectRow, project_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    s.commit()
    return _out(p, role_in(s, user.id, project_id).value)


@router.delete("/{project_id}")
def remove_project(project_id: int, confirm: str, user=Depends(project_access(Role.OWNER)), s: Session = Depends(get_session)):
    if confirm != s.get(ProjectRow, project_id).name:
        raise HTTPException(422, "Для видалення введіть точну назву проєкту")
    try:
        delete_project(s, project_id)
    except ActionRefused as exc:
        raise HTTPException(409, str(exc))
    return {"ok": True}
