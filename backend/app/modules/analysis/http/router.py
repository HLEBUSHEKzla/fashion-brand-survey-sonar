from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.analysis.api import insights, saturation_data, themes
from app.modules.identity.api import project_access
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["analysis"])


@router.get("/themes")
def get_themes(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return themes(s, project_id)


@router.get("/saturation")
def get_saturation(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return saturation_data(s, project_id)


@router.get("/insights")
def get_insights(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return insights(s, project_id)
