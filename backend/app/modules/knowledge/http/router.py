from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.knowledge.api import KINDS, add_document, check_document, documents, remove_document
from app.modules.knowledge.domain.readers import read_text
from app.modules.llm.api import BudgetExceeded
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/knowledge", tags=["knowledge"])


class DocIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100_000)
    kind: str = "internal"

    @field_validator("kind")
    @classmethod
    def known_kind(cls, v: str) -> str:
        if v not in KINDS:
            raise ValueError(f"Тип документа: {', '.join(KINDS)}")
        return v


@router.get("")
def list_docs(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return documents(s, project_id)


@router.post("")
def new_doc(project_id: int, body: DocIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    d = add_document(s, project_id, body.title, body.text, body.kind)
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


@router.post("/files")
async def upload_doc(project_id: int, file: UploadFile = File(...), kind: str = Form("internal"),
                     user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Файл більший за 10 МБ")
    if kind not in KINDS:
        raise HTTPException(422, f"Тип документа: {', '.join(KINDS)}")
    name = file.filename or "document.txt"
    try:
        text = read_text(name, data)
    except ValueError as exc:
        raise HTTPException(422, f"Файл не додано: {exc}")
    d = add_document(s, project_id, name[:200], text, kind)
    return {"id": d.id, "version": d.version, "chars": len(text)}


@router.delete("/{doc_id}")
def delete_doc(project_id: int, doc_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        remove_document(s, project_id, doc_id)
    except KeyError:
        raise HTTPException(404, "Документ не знайдено")
    return {"ok": True}
