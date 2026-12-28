from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy.orm import Session

from app.modules.identity.api import project_access
from app.modules.reporting.api import TABLES, report_markdown, table_csv
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["reporting"])


@router.get("/report.md", response_class=PlainTextResponse)
def get_report(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return PlainTextResponse(report_markdown(s, project_id), media_type="text/markdown; charset=utf-8")


@router.get("/export/{table}.csv")
def get_table(project_id: int, table: str, user=Depends(project_access()), s: Session = Depends(get_session)):
    if table not in TABLES:
        raise HTTPException(404, f"Таблиці: {', '.join(TABLES)}")
    return Response(table_csv(s, project_id, table), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={table}.csv"})
