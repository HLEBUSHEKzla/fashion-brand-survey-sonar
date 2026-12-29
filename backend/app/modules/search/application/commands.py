"""Чат з дослідженням. У MVP весь знеособлений корпус іде в контекст з кешем замість RAG (ТЗ, А13)."""
import json
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.projects.api import get_context
from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import ModelRole, documents_block, get_gateway
from app.modules.methods.api import faithfulness, is_verbatim
from app.shared.db import Base, utcnow
from app.shared.events import collect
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


class ClaimCheck(BaseModel):
    index: int
    supported: bool


class VerifyOut(BaseModel):
    checks: list[ClaimCheck]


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
    pages = [x for part in collect(s, "ChatSources", {"project_id": project_id}) for x in part["sources"]]
    if not by_code and not pages:
        raise ValueError("Ще немає ні відповідей людей, ні рішень у книзі: питати поки ні про що")
    by_code |= {p["id"]: {"code": p["id"], "text": p["text"], "respondent": p["title"], "source_type": "book"} for p in pages}
    history = list(s.scalars(select(ChatMessageRow).where(ChatMessageRow.project_id == project_id,
                                                          ChatMessageRow.user_id == user_id)
                             .order_by(ChatMessageRow.id.desc()).limit(HISTORY_TURNS)))[::-1]
    hist = "".join(f"<turn>\nПитання: {h.question}\nВідповідь: {h.answer}\n</turn>\n" for h in history)
    system, _ = load_prompt("search", "chat", goods=get_context(s, project_id).goods)
    shelf = "\n".join(f'<page id="{p["id"]}" title="{p["title"]}">\n{p["text"]}\n</page>' for p in pages)
    user = (f"<brand_book>\n{shelf}\n</brand_book>\n" if pages else "") + (f"<history>\n{hist}</history>\n" if hist else "") + f"<question>\n{question}\n</question>"
    res = get_gateway().run(task="search.chat", system=system, user=user, schema=AnswerOut, effort="low",
                            max_tokens=8000, cached_context=corpus, project_id=project_id)
    out = res.parsed
    cites = []
    for c in out.citations:
        f = by_code.get(c.fragment_id)
        ok = bool(f) and is_verbatim(c.quote, f["text"], case_sensitive=False)
        cites.append({"fragment_id": c.fragment_id, "quote": c.quote, "verified": ok,
                      "respondent": f["respondent"] if f else None, "source_type": f["source_type"] if f else None})
    supported = verify_claims(project_id, out.claims, by_code)
    faith = faithfulness(supported) if supported else None
    row = ChatMessageRow(project_id=project_id, user_id=user_id, question=question, answer=out.answer, citations=cites,
                         insufficient=out.insufficient_evidence, respondents=out.respondents_for, faithfulness=faith)
    s.add(row)
    s.commit()
    return _out(row, out.respondents_against)


def verify_claims(project_id: int, claims: list[Claim], by_code: dict[str, dict]) -> list[bool]:
    """Faithfulness (А17, RAGAS): інша модель перевіряє, чи твердження випливає з названих фрагментів."""
    linked = [bool(c.fragment_ids) and all(f in by_code for f in c.fragment_ids) for c in claims]
    todo = [{"index": i, "claim": c.text, "fragments": [{"id": f, "respondent": by_code[f]["respondent"], "text": by_code[f]["text"]}
                                                       for f in c.fragment_ids]} for i, c in enumerate(claims) if linked[i]]
    if not todo:
        return linked
    system, _ = load_prompt("search", "verify")
    res = get_gateway().run(task="search.verify", system=system, schema=VerifyOut, role=ModelRole.SKEPTIC, effort="low", max_tokens=4000,
                            user=f"<claims>\n{json.dumps(todo, ensure_ascii=False, indent=1)}\n</claims>\nПеревір кожне твердження.",
                            project_id=project_id)
    verdict = {c.index: c.supported for c in res.parsed.checks}
    return [ok and verdict.get(i, False) for i, ok in enumerate(linked)]


def _out(r: ChatMessageRow, against: int | None = None) -> dict:
    return {"id": r.id, "question": r.question, "answer": r.answer, "citations": r.citations,
            "insufficient_evidence": r.insufficient, "respondents_for": r.respondents, "respondents_against": against,
            "faithfulness": r.faithfulness, "at": r.created_at.isoformat()}


def history(s: Session, project_id: int, user_id: int) -> list[dict]:
    rows = s.scalars(select(ChatMessageRow).where(ChatMessageRow.project_id == project_id,
                                                  ChatMessageRow.user_id == user_id).order_by(ChatMessageRow.id))
    return [_out(r) for r in rows]
