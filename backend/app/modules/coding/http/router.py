from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.coding.api import codebook, codings, edit_code
from app.modules.identity.api import Role, project_access
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["coding"])


class CodePatch(BaseModel):
    name: str | None = None
    definition: str | None = None
    include: str | None = None
    exclude: str | None = None
    example: str | None = None


@router.get("/codebook")
def get_codebook(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return codebook(s, project_id)


@router.put("/codebook/codes/{code_id}")
def put_code(project_id: int, code_id: str, body: CodePatch, user=Depends(project_access(Role.ANALYST)),
             s: Session = Depends(get_session)):
    try:
        return edit_code(s, project_id, code_id, body.model_dump(exclude_none=True))
    except (KeyError, AttributeError):
        raise HTTPException(404, "Код не знайдено")


@router.get("/codings")
def get_codings(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return codings(s, project_id)
