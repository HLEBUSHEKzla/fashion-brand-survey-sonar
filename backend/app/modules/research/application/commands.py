"""Пошук в інтернеті (ReAct-агент з інструментом лише на читання — серверний web_search Claude).

Знайдене зберігається окремо від даних респондентів і ніколи не стає доказом сигналу.
"""
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.projects.api import get_context
from app.modules.llm.api import get_gateway
from app.modules.research.domain.query import leaks
from app.shared.db import Base, utcnow
from app.shared.prompts import load_prompt

MAX_SEARCHES = 4


class SearchRunRow(Base):
    __tablename__ = "search_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    query: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[list] = mapped_column(JSON, default=list)  # [{title, url, claim, reliability, reason}]
    status: Mapped[str] = mapped_column(String(20), default="ok")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SourceOut(BaseModel):
    title: str
    url: str
    claim: str = Field(description="що саме джерело стверджує щодо запиту")
    reliability: str = Field(description="high | medium | low")
    reason: str


class ResearchOut(BaseModel):
    summary: str
    sources: list[SourceOut]
    insufficient_evidence: str | None = None


def search(s: Session, project_id: int, query: str, built: bool = False) -> dict:
    """built: запит склав код із публічної назви й адреси конкурента, особистого там бути не може."""
    from app.modules.research.application.literature import _names, private_texts

    if not built and (why := leaks(query, _names(s, project_id), private_texts(s, project_id), numbers=False)):
        raise ValueError(f"Цей запит не піде назовні, у ньому є {', '.join(why)}. Опишіть тему загальними словами")
    system, _ = load_prompt("research", "searcher", goods=get_context(s, project_id).goods)
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": MAX_SEARCHES}]
    user = f"<request>\n{query}\n</request>\nЗнайди джерела, оціни їхню надійність і поверни результат за схемою."
    res = get_gateway().run(task="research.web", system=system, user=user, schema=ResearchOut, effort="low",
                            max_tokens=12000, project_id=project_id, tools=tools)
    out = res.parsed
    row = SearchRunRow(project_id=project_id, query=query, summary=out.summary,
                       sources=[x.model_dump() for x in out.sources if x.url.startswith("http")])
    s.add(row)
    s.commit()
    return _out(row)


def _out(r: SearchRunRow) -> dict:
    return {"id": r.id, "query": r.query, "summary": r.summary, "sources": r.sources, "at": r.created_at.isoformat(),
            "note": "Зовнішні джерела — контекст, а не дані респондентів. Як доказ сигналу не використовуються."}


def runs(s: Session, project_id: int) -> list[dict]:
    return [_out(r) for r in s.scalars(select(SearchRunRow).where(SearchRunRow.project_id == project_id)
                                       .order_by(SearchRunRow.id.desc()))]
