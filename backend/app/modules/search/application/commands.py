"""Чат з дослідженням. У MVP весь знеособлений корпус іде в контекст з кешем замість RAG (ТЗ, А13)."""
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import documents_block, get_gateway
from app.modules.methods.api import faithfulness, is_verbatim
from app.shared.db import Base, utcnow
from app.shared.prompts import load_prompt

HISTORY_TURNS = 4


class ChatMessageRow(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    insufficient: Mapped[str | None] = mapped_column(Text)
    respondents: Mapped[int] = mapped_column(Integer, default=0)
    faithfulness: Mapped[float | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Citation(BaseModel):
    fragment_id: str
    quote: str = Field(description="дослівна цитата з фрагмента")


class Claim(BaseModel):
    text: str
    fragment_ids: list[str]


class AnswerOut(BaseModel):
    citations: list[Citation]
    answer: str
    claims: list[Claim] = Field(description="твердження відповіді з фрагментами, на які кожне спирається")
    respondents_for: int
    respondents_against: int
    insufficient_evidence: str | None = None


def corpus_context(s: Session, project_id: int) -> tuple[str, dict[str, dict]]:
    """Стабільний текст корпусу: однаковий між викликами, тож кеш промпту спрацьовує."""
    frags = fragments(s, project_id, limit=100000)
    frags.sort(key=lambda f: (f["respondent"], f["code"]))
    return documents_block(corpus_documents(frags)), {f["code"]: f for f in frags}


def ask(s: Session, project_id: int, user_id: int, question: str) -> dict:
    corpus, by_code = corpus_context(s, project_id)
    if not by_code:
        raise ValueError("Корпус порожній: спершу імпортуйте дані")
    history = list(s.scalars(select(ChatMessageRow).where(ChatMessageRow.project_id == project_id,
                                                          ChatMessageRow.user_id == user_id)
                             .order_by(ChatMessageRow.id.desc()).limit(HISTORY_TURNS)))[::-1]
    hist = "".join(f"<turn>\nПитання: {h.question}\nВідповідь: {h.answer}\n</turn>\n" for h in history)
    system, _ = load_prompt("search", "chat")
    user = (f"<history>\n{hist}</history>\n" if hist else "") + f"<question>\n{question}\n</question>"
    res = get_gateway().run(task="search.chat", system=system, user=user, schema=AnswerOut, effort="low",
                            max_tokens=8000, cached_context=corpus, project_id=project_id)
    out = res.parsed
    cites = []
    for c in out.citations:
        f = by_code.get(c.fragment_id)
        ok = bool(f) and is_verbatim(c.quote, f["text"], case_sensitive=False)
        cites.append({"fragment_id": c.fragment_id, "quote": c.quote, "verified": ok,
                      "respondent": f["respondent"] if f else None, "source_type": f["source_type"] if f else None})
    # faithfulness (А17): частка тверджень, усі фрагменти яких існують у корпусі
    supported = [bool(cl.fragment_ids) and all(fid in by_code for fid in cl.fragment_ids) for cl in out.claims]
    faith = faithfulness(supported) if supported else None
    row = ChatMessageRow(project_id=project_id, user_id=user_id, question=question, answer=out.answer, citations=cites,
                         insufficient=out.insufficient_evidence, respondents=out.respondents_for, faithfulness=faith)
    s.add(row)
    s.commit()
    return _out(row, out.respondents_against)


def _out(r: ChatMessageRow, against: int | None = None) -> dict:
    return {"id": r.id, "question": r.question, "answer": r.answer, "citations": r.citations,
            "insufficient_evidence": r.insufficient, "respondents_for": r.respondents, "respondents_against": against,
            "faithfulness": r.faithfulness, "at": r.created_at.isoformat()}


def history(s: Session, project_id: int, user_id: int) -> list[dict]:
    rows = s.scalars(select(ChatMessageRow).where(ChatMessageRow.project_id == project_id,
                                                  ChatMessageRow.user_id == user_id).order_by(ChatMessageRow.id))
    return [_out(r) for r in rows]
