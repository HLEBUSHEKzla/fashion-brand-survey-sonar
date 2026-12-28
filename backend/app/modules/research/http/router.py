from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.llm.api import BudgetExceeded, LLMOutputError
from app.modules.research.api import runs, search
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/research", tags=["research"])


class QueryIn(BaseModel):
    query: str = Field(min_length=3, max_length=500)


@router.post("")
def post_search(project_id: int, body: QueryIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return search(s, project_id, body.query)
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))
    except LLMOutputError as exc:
        raise HTTPException(502, str(exc))


@router.get("")
def get_runs(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return runs(s, project_id)
