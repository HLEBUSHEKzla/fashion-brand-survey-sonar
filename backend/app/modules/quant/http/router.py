from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.quant.api import demo_results_csv, import_results, wave2
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/wave2", tags=["quant"])


@router.get("")
def get_wave2(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return wave2(s, project_id)


@router.post("/results")
async def post_results(project_id: int, file: UploadFile = File(...), user=Depends(project_access(Role.ANALYST)),
                       s: Session = Depends(get_session)):
    try:
        return import_results(s, project_id, await file.read())
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, str(exc))


@router.get("/demo-results.csv")
def get_demo_csv(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    """Синтетичні відповіді другої хвилі, щоб показати розрахунки без реального опитування."""
    try:
        data = demo_results_csv(s, project_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return Response(data, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=wave2_demo.csv"})


@router.post("/demo-results")
def post_demo_results(project_id: int, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return import_results(s, project_id, demo_results_csv(s, project_id))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
