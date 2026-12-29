"""Конкуренти з урахуванням рівня ринку: люкс не порівнюється з масмаркетом напряму."""
import json

from pydantic import BaseModel, Field
from sqlalchemy import JSON, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.llm.api import get_gateway
from app.modules.projects.api import get_context
from app.modules.research.api import search
from app.shared.db import Base
from app.shared.prompts import load_prompt

TIERS = {"mass": "масмаркет", "mid": "середній", "niche": "нішевий локальний", "premium": "преміум", "luxury": "люкс"}


class CompetitorRow(Base):
    __tablename__ = "competitors"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(200))
    tier: Mapped[str] = mapped_column(String(20))
    url: Mapped[str] = mapped_column(String(300), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    profile: Mapped[dict] = mapped_column(JSON, default=dict)
    facts: Mapped[dict | None] = mapped_column(JSON, default=dict)  # ціни за категоріями, що розпродано й коли, критика покупців


SCALE = [1, 5]  # обидві осі карти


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
    expressiveness: int = Field(description="1 — суто функціональна базова річ, 5 — річ для самовираження")
    price_level: int = Field(description="1 — найдешевший сегмент ринку, 5 — люкс")
    brand_expressiveness: int = Field(description="та сама шкала 1–5 для нашого бренду за його ДНК")
    brand_price_level: int = Field(description="та сама шкала 1–5 для нашого бренду за його ДНК")


def add(s: Session, project_id: int, name: str, tier: str, url: str = "", notes: str = "") -> CompetitorRow:
    row = CompetitorRow(project_id=project_id, name=name, tier=tier if tier in TIERS else "niche", url=url, notes=notes)
    s.add(row)
    s.commit()
    return row


def analyze(s: Session, project_id: int, competitor_id: int, web: bool = False) -> dict:
    c = s.get(CompetitorRow, competitor_id)
    if not c or c.project_id != project_id:
        raise KeyError(competitor_id)
    ctx = get_context(s, project_id)
    facts, sources = "", []
    if web:
        found = search(s, project_id, f"Бренд {c.name} {c.url}: асортимент ({ctx.goods}), ціни в гривнях, позиціонування, для кого, відгуки", built=True)
        sources = found["sources"]
        facts = f"<web_facts>\n{json.dumps(sources, ensure_ascii=False, indent=1)}\n</web_facts>\n"
    system, _ = load_prompt("competitors", "analyst", goods=ctx.goods)
    user = (f"<brand_dna>\n{ctx.brand_dna[:4000]}\n</brand_dna>\n"
            f'<competitor name="{c.name}" tier="{TIERS[c.tier]}" url="{c.url}">\n{c.notes}\n</competitor>\n{facts}'
            "Склади профіль конкурента за схемою.")
    res = get_gateway().run(task="competitors.profile", system=system, user=user, schema=ProfileOut, effort="low",
                            max_tokens=6000, project_id=project_id)
    p = res.parsed.model_dump()
    for k in ("expressiveness", "price_level", "brand_expressiveness", "brand_price_level"):
        p[k] = max(SCALE[0], min(SCALE[1], p[k]))
    p["sources"] = sources
    c.profile = p
    s.commit()
    return out(c)


def out(c: CompetitorRow) -> dict:
    return {"id": c.id, "name": c.name, "tier": c.tier, "tier_label": TIERS.get(c.tier, c.tier), "url": c.url,
            "notes": c.notes, "profile": c.profile, "facts": {"prices": [], "sold_out": [], "reviews": [], "strong": "", "weak": "", "take": "", **(c.facts or {})}}


def listing(s: Session, project_id: int) -> list[dict]:
    return [out(c) for c in s.scalars(select(CompetitorRow).where(CompetitorRow.project_id == project_id).order_by(CompetitorRow.id))]


def update(s: Session, project_id: int, competitor_id: int, patch: dict) -> dict:
    c = s.get(CompetitorRow, competitor_id)
    if not c or c.project_id != project_id:
        raise KeyError(competitor_id)
    if patch.get("tier", c.tier) not in TIERS:
        raise ValueError(f"Рівень ринку: {', '.join(TIERS)}")
    for k, v in patch.items():
        setattr(c, k, v)
    s.commit()
    return out(c)


def remove(s: Session, project_id: int, competitor_id: int) -> None:
    c = s.get(CompetitorRow, competitor_id)
    if not c or c.project_id != project_id:
        raise KeyError(competitor_id)
    s.delete(c)
    s.commit()


def positioning_map(s: Session, project_id: int) -> dict:
    known = listing(s, project_id)
    rows = [c for c in known if c["profile"].get("price_level")]
    points = [{"name": c["name"], "tier": c["tier"], "x": c["profile"]["expressiveness"], "y": c["profile"]["price_level"], "own": False}
              for c in rows]
    if rows:
        points.append({"name": "Наш бренд", "tier": "own", "own": True,
                       "x": round(sum(c["profile"]["brand_expressiveness"] for c in rows) / len(rows), 1),
                       "y": round(sum(c["profile"]["brand_price_level"] for c in rows) / len(rows), 1)})
    return {"axes": {"x": ["функціональна база", "самовираження"], "y": ["дешевше", "дорожче"]}, "scale": SCALE, "points": points,
            "missing": [c["name"] for c in known if c not in rows],
            "note": "Місця на карті — оцінка моделі за нотатками, знайденими фактами і ДНК бренду. Це ілюстрація для обговорення, а не вимірювання."}
