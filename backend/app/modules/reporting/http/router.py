from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.modules.identity.api import project_access
from app.modules.reporting.api import report_markdown
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["reporting"])


@router.get("/report.md", response_class=PlainTextResponse)
def get_report(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return PlainTextResponse(report_markdown(s, project_id), media_type="text/markdown; charset=utf-8")
