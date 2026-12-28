from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import project_access
from app.modules.llm.api import BudgetExceeded, LLMOutputError
from app.modules.search.api import ask, history
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/chat", tags=["search"])


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@router.post("")
def post_question(project_id: int, body: AskIn, user=Depends(project_access()), s: Session = Depends(get_session)):
    try:
        return ask(s, project_id, user.id, body.question)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))
    except LLMOutputError as exc:
        raise HTTPException(502, str(exc))


@router.get("")
def get_history(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return history(s, project_id, user.id)
