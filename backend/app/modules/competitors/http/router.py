from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.competitors.api import TIERS, add, analyze, clean, import_table, listing, out, positioning_map, price_map, remove, update
from app.modules.identity.api import Role, project_access
from app.modules.llm.api import BudgetExceeded
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/competitors", tags=["competitors"])


class CompetitorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tier: str = "niche"
    url: str = ""
    notes: str = ""


class MarketIn(BaseModel):
    prices: list[dict] = []
    sold_out: list[dict] = []
    reviews: list[str] = []
    strong: str = ""
    weak: str = ""
    take: str = ""


class CompetitorPatch(BaseModel):
    facts: MarketIn | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tier: str | None = None
    url: str | None = None
    notes: str | None = None


@router.get("/map")
def get_map(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return positioning_map(s, project_id)


@router.get("/prices")
def get_prices(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return price_map(s, project_id)


@router.post("/import")
async def post_table(project_id: int, file: UploadFile = File(...), user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(413, "Таблиця більша за 2 МБ")
    try:
        return import_table(s, project_id, data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) and not isinstance(exc, UnicodeDecodeError) else "Збережіть таблицю як CSV у кодуванні UTF-8")


@router.get("")
def list_competitors(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return listing(s, project_id)


@router.post("")
def new_competitor(project_id: int, body: CompetitorIn, user=Depends(project_access(Role.FOUNDER)),
                   s: Session = Depends(get_session)):
    if body.tier not in TIERS:
        raise HTTPException(422, f"Рівень ринку: {', '.join(TIERS)}")
    return out(add(s, project_id, body.name, body.tier, body.url, body.notes))


@router.post("/{competitor_id}/analyze")
def analyze_one(project_id: int, competitor_id: int, web: bool = False, user=Depends(project_access(Role.FOUNDER)),
                s: Session = Depends(get_session)):
    try:
        return analyze(s, project_id, competitor_id, web)
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    except BudgetExceeded as exc:
        raise HTTPException(402, str(exc))


@router.patch("/{competitor_id}")
def patch_competitor(project_id: int, competitor_id: int, body: CompetitorPatch, user=Depends(project_access(Role.FOUNDER)),
                     s: Session = Depends(get_session)):
    try:
        patch = body.model_dump(exclude_none=True)
        if "facts" in patch:
            patch["facts"] = clean(patch["facts"])
        return update(s, project_id, competitor_id, patch)
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.delete("/{competitor_id}")
def delete_competitor(project_id: int, competitor_id: int, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    try:
        remove(s, project_id, competitor_id)
    except KeyError:
        raise HTTPException(404, "Конкурента не знайдено")
    return {"ok": True}
