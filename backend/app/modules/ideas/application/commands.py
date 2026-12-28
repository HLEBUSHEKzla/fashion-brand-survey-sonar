"""Банк ідей: оцінка проти сигналів, ДНК бренду і конкурентів, pre-mortem і найдешевший тест."""
import json
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.competitors.api import listing as competitors
from app.modules.knowledge.api import context_text
from app.modules.llm.api import get_gateway
from app.modules.prioritization.api import signal_rows
from app.modules.projects.api import get_context
from app.shared.db import Base, utcnow
from app.shared.prompts import load_prompt


class IdeaRow(Base):
    __tablename__ = "ideas"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(String(120), default="")
    assessment: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssessmentOut(BaseModel):
    supporting_signals: list[str]
    contradicting_signals: list[str]
    data_says: str = Field(description="що кажуть дані, з рівнем доказовості")
    dna_fit: str
    competitor_note: str
    pre_mortem: list[str]
    cheapest_test: str
    unknowns: str
    insufficient_evidence: str | None = None


def add(s: Session, project_id: int, title: str, description: str, author: str) -> IdeaRow:
    row = IdeaRow(project_id=project_id, title=title, description=description, author=author)
    s.add(row)
    s.commit()
    return row


def assess(s: Session, project_id: int, idea_id: int) -> dict:
    idea = s.get(IdeaRow, idea_id)
    if not idea or idea.project_id != project_id:
        raise KeyError(idea_id)
    ctx = get_context(s, project_id)
    sigs = [{"key": x.key, "claim": x.claim, "level": x.level_label, "respondents": x.n_respondents,
             "skeptic": (x.skeptic or {}).get("verdict")} for x in signal_rows(s, project_id)]
    comps = [{"name": c["name"], "tier": c["tier_label"], "positioning": c["profile"].get("positioning", c["notes"])}
             for c in competitors(s, project_id)]
    system, _ = load_prompt("ideas", "assessor")
    user = (f"<brand_dna>\n{ctx.brand_dna[:4000]}\n</brand_dna>\n"
            f"<signals>\n{json.dumps(sigs, ensure_ascii=False, indent=1)}\n</signals>\n"
            f"<competitors>\n{json.dumps(comps, ensure_ascii=False)}\n</competitors>\n"
            f"<knowledge_base>\n{context_text(s, project_id, 3000)}\n</knowledge_base>\n"
            f"<idea title=\"{idea.title}\">\n{idea.description}\n</idea>\n"
            "Оціни ідею за схемою.")
    res = get_gateway().run(task="ideas.assess", system=system, user=user, schema=AssessmentOut, effort="low",
                            max_tokens=8000, project_id=project_id)
    valid = {x["key"] for x in sigs}
    a = res.parsed.model_dump()
    a["supporting_signals"] = [k for k in a["supporting_signals"] if k in valid]
    a["contradicting_signals"] = [k for k in a["contradicting_signals"] if k in valid]
    idea.assessment = a
    s.commit()
    return out(idea)


def out(i: IdeaRow) -> dict:
    return {"id": i.id, "title": i.title, "description": i.description, "author": i.author,
            "assessment": i.assessment, "created_at": i.created_at.isoformat()}


def listing(s: Session, project_id: int) -> list[dict]:
    return [out(i) for i in s.scalars(select(IdeaRow).where(IdeaRow.project_id == project_id).order_by(IdeaRow.id.desc()))]
