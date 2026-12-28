"""Конкуренти з урахуванням рівня ринку: люкс не порівнюється з масмаркетом напряму."""
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.llm.api import get_gateway
from app.modules.projects.api import get_context
from app.shared.db import Base
from app.shared.prompts import load_prompt

TIERS = {"mass": "масмаркет", "niche": "нішевий локальний", "premium": "преміум", "luxury": "люкс"}


class CompetitorRow(Base):
    __tablename__ = "competitors"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(200))
    tier: Mapped[str] = mapped_column(String(20))
    url: Mapped[str] = mapped_column(String(300), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    profile: Mapped[dict] = mapped_column(JSON, default=dict)


class ProfileOut(BaseModel):
    positioning: str
    audience: str
    aesthetic: str
    price_note: str
    strengths: list[str]
    gaps: list[str] = Field(description="чого бракує з погляду потреб аудиторії")
    comparability: str = Field(description="наскільки коректно порівнювати з брендом з огляду на рівень ринку")
    overlap: str = Field(description="де конкурент перетинається з ДНК бренду, а де ні")
    unknowns: str


def add(s: Session, project_id: int, name: str, tier: str, url: str = "", notes: str = "") -> CompetitorRow:
    row = CompetitorRow(project_id=project_id, name=name, tier=tier if tier in TIERS else "niche", url=url, notes=notes)
    s.add(row)
    s.commit()
    return row


def analyze(s: Session, project_id: int, competitor_id: int) -> dict:
    c = s.get(CompetitorRow, competitor_id)
    if not c or c.project_id != project_id:
        raise KeyError(competitor_id)
    ctx = get_context(s, project_id)
    system, _ = load_prompt("competitors", "analyst")
    user = (f"<brand_dna>\n{ctx.brand_dna[:4000]}\n</brand_dna>\n"
            f'<competitor name="{c.name}" tier="{TIERS[c.tier]}" url="{c.url}">\n{c.notes}\n</competitor>\n'
            "Склади профіль конкурента за схемою.")
    res = get_gateway().run(task="competitors.profile", system=system, user=user, schema=ProfileOut, effort="low",
                            max_tokens=6000, project_id=project_id)
    c.profile = res.parsed.model_dump()
    s.commit()
    return out(c)


def out(c: CompetitorRow) -> dict:
    return {"id": c.id, "name": c.name, "tier": c.tier, "tier_label": TIERS.get(c.tier, c.tier), "url": c.url,
            "notes": c.notes, "profile": c.profile}


def listing(s: Session, project_id: int) -> list[dict]:
    return [out(c) for c in s.scalars(select(CompetitorRow).where(CompetitorRow.project_id == project_id).order_by(CompetitorRow.id))]
