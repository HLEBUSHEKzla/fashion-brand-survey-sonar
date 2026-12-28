from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.ideas.api import add, assess, listing, out, remove, update
from app.modules.llm.api import BudgetExceeded
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/ideas", tags=["ideas"])


class IdeaIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""


class IdeaPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: str | None = None
    test_threshold: str | None = None
    test_result: str | None = None


@router.get("")
def list_ideas(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return listing(s, project_id)


@router.post("")
def new_idea(project_id: int, body: IdeaIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    return out(add(s, project_id, body.title, body.description, user.name))


@router.post("/{idea_id}/assess")
def assess_idea(project_id: int, idea_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return assess(s, project_id, idea_id)
    except KeyError:
        raise HTTPException(404, "Ідею не знайдено")
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))


@router.patch("/{idea_id}")
def patch_idea(project_id: int, idea_id: int, body: IdeaPatch, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return update(s, project_id, idea_id, body.model_dump(exclude_none=True))
    except KeyError:
        raise HTTPException(404, "Ідею не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.delete("/{idea_id}")
def delete_idea(project_id: int, idea_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        remove(s, project_id, idea_id)
    except KeyError:
        raise HTTPException(404, "Ідею не знайдено")
    return {"ok": True}
