from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.knowledge.api import add_document, check_document, documents
from app.modules.llm.api import BudgetExceeded
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/knowledge", tags=["knowledge"])


class DocIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100_000)


@router.get("")
def list_docs(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return documents(s, project_id)


@router.post("")
def new_doc(project_id: int, body: DocIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    d = add_document(s, project_id, body.title, body.text)
    return {"id": d.id, "version": d.version}


@router.post("/{doc_id}/check")
def check(project_id: int, doc_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        check_document(s, project_id, doc_id)
    except KeyError:
        raise HTTPException(404, "Документ не знайдено")
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))
    return [d for d in documents(s, project_id) if d["id"] == doc_id][0]
