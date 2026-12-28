from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.identity.api import project_access
from app.modules.prioritization.api import signals
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["prioritization"])


@router.get("/signals")
def get_signals(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return signals(s, project_id)
