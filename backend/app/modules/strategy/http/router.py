from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.strategy.api import alternatives, save_business
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["strategy"])


class BusinessIn(BaseModel):
    price: float
    unit_cost: float
    conversion_pct: float
    ads_pct: float = 0
    ops_pct: float = 0
    batch: float = 0


@router.get("/alternatives")
def get_alternatives(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return alternatives(s, project_id)


@router.put("/alternatives/{key}/business")
def put_business(project_id: int, key: str, body: BusinessIn, user=Depends(project_access(Role.ANALYST)),
                 s: Session = Depends(get_session)):
    try:
        return save_business(s, project_id, key, body.model_dump())
    except KeyError:
        raise HTTPException(404, "Альтернативу не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
