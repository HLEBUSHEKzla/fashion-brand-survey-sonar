from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.identity.api import project_access
from app.modules.strategy.api import alternatives
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["strategy"])


@router.get("/alternatives")
def get_alternatives(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return alternatives(s, project_id)
