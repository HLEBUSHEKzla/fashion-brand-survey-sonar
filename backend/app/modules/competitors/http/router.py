from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.competitors.api import TIERS, add, analyze, listing, out, positioning_map, remove, update
from app.modules.identity.api import Role, project_access
from app.modules.llm.api import BudgetExceeded
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/competitors", tags=["competitors"])


class CompetitorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tier: str = "niche"
    url: str = ""
    notes: str = ""


class CompetitorPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tier: str | None = None
    url: str | None = None
    notes: str | None = None


@router.get("/map")
def get_map(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return positioning_map(s, project_id)


@router.get("")
def list_competitors(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return listing(s, project_id)


@router.post("")
def new_competitor(project_id: int, body: CompetitorIn, user=Depends(project_access(Role.ANALYST)),
                   s: Session = Depends(get_session)):
    if body.tier not in TIERS:
        raise HTTPException(422, f"Рівень ринку: {', '.join(TIERS)}")
    return out(add(s, project_id, body.name, body.tier, body.url, body.notes))


@router.post("/{competitor_id}/analyze")
def analyze_one(project_id: int, competitor_id: int, web: bool = False, user=Depends(project_access(Role.ANALYST)),
                s: Session = Depends(get_session)):
    try:
        return analyze(s, project_id, competitor_id, web)
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))


@router.patch("/{competitor_id}")
def patch_competitor(project_id: int, competitor_id: int, body: CompetitorPatch, user=Depends(project_access(Role.ANALYST)),
                     s: Session = Depends(get_session)):
    try:
        return update(s, project_id, competitor_id, body.model_dump(exclude_none=True))
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.delete("/{competitor_id}")
def delete_competitor(project_id: int, competitor_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        remove(s, project_id, competitor_id)
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    return {"ok": True}
