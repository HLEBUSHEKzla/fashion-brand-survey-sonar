from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.llm.api import BudgetExceeded, LLMOutputError, LLMUnavailable
from app.modules.research.api import check, literature, runs, search
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/research", tags=["research"])


class QueryIn(BaseModel):
    query: str = Field(min_length=3, max_length=500)


class CheckIn(BaseModel):
    texts: list[str] = Field(default_factory=list, max_length=5)


@router.get("/literature")
def get_literature(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return literature(s, project_id)


@router.post("/literature")
def post_literature(project_id: int, body: CheckIn, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    try:
        return check(s, project_id, body.texts or None)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))
    except LLMUnavailable as exc:
        raise HTTPException(503, str(exc))


@router.post("")
def post_search(project_id: int, body: QueryIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return search(s, project_id, body.query)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))
    except LLMOutputError as exc:
        raise HTTPException(502, str(exc))


@router.get("")
def get_runs(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return runs(s, project_id)
