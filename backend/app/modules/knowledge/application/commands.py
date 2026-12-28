"""База знань: документи з версіями і перевірка тверджень проти даних респондентів."""
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.llm.api import get_gateway
from app.modules.search.api import corpus_context
from app.shared.db import Base, utcnow
from app.shared.prompts import load_prompt


class DocumentRow(Base):
    __tablename__ = "kb_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(12), default="internal")  # internal | external | expert | sales
    version: Mapped[int] = mapped_column(Integer, default=1)
    claims: Mapped[list] = mapped_column(JSON, default=list)  # [{text, status, fragment_ids, note}]
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


KINDS = ("internal", "external", "expert", "sales")


class ClaimOut(BaseModel):
    text: str
    status: str
    fragment_ids: list[str]
    note: str


class CheckOut(BaseModel):
    claims: list[ClaimOut]


def add_document(s: Session, project_id: int, title: str, text: str, kind: str = "internal") -> DocumentRow:
    prev = s.scalar(select(DocumentRow).where(DocumentRow.project_id == project_id, DocumentRow.title == title))
    if prev:
        prev.text, prev.version, prev.claims, prev.checked_at = text, prev.version + 1, [], None
        prev.kind = kind
        s.commit()
        return prev
    row = DocumentRow(project_id=project_id, title=title, text=text, kind=kind if kind in KINDS else "internal")
    s.add(row)
    s.commit()
    return row


def check_document(s: Session, project_id: int, doc_id: int) -> DocumentRow:
    doc = s.get(DocumentRow, doc_id)
    if not doc or doc.project_id != project_id:
        raise KeyError(doc_id)
    corpus, by_code = corpus_context(s, project_id)
    system, _ = load_prompt("knowledge", "checker")
    user = (f'<kb_document index="{doc.id}" source="{doc.title}" version="{doc.version}">\n{doc.text}\n</kb_document>\n'
            "Виділи твердження документа, перевір кожне проти фрагментів і поверни результат за схемою.")
    res = get_gateway().run(task="knowledge.check", system=system, user=user, schema=CheckOut, effort="low",
                            max_tokens=10000, cached_context=corpus, project_id=project_id)
    statuses = {"supported", "contradicted", "not_covered", "needs_source"}
    doc.claims = [{"text": c.text, "status": c.status if c.status in statuses else "not_covered",
                   "fragment_ids": [f for f in c.fragment_ids if f in by_code], "note": c.note} for c in res.parsed.claims]
    doc.checked_at = utcnow()
    s.commit()
    return doc


def documents(s: Session, project_id: int) -> list[dict]:
    rows = s.scalars(select(DocumentRow).where(DocumentRow.project_id == project_id).order_by(DocumentRow.id))
    return [{"id": d.id, "title": d.title, "kind": d.kind or "internal", "text": d.text, "version": d.version, "claims": d.claims,
             "checked_at": d.checked_at.isoformat() if d.checked_at else None} for d in rows]


def context_text(s: Session, project_id: int, limit: int = 6000) -> str:
    """Короткий зріз бази знань для інших модулів (ідеї, стратегія). Лише контекст, не докази."""
    out = []
    for d in documents(s, project_id):
        out.append(f"## {d['title']}\n{d['text'][:2000]}")
    return "\n\n".join(out)[:limit]


def remove_document(s: Session, project_id: int, doc_id: int) -> None:
    d = s.get(DocumentRow, doc_id)
    if not d or d.project_id != project_id:
        raise KeyError(doc_id)
    s.delete(d)
    s.commit()
