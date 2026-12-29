from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.ingestion.api import (
    data_quality,
    delete_respondent,
    edit_fragment,
    fragments,
    groups,
    import_file,
    respondents,
    set_audience,
    update_respondent,
)
from app.modules.integrations.api import fetch_sheet_csv
from app.modules.survey_plan.api import get_plan, question_index
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["ingestion"])

MAX_FILE = 10 * 1024 * 1024


class SheetIn(BaseModel):
    url: str


class AudienceIn(BaseModel):
    codes: list[str]
    audience: str


class RespondentPatch(BaseModel):
    audience: str | None = None
    transcript_verified: bool | None = None
    speaker_roles: dict[str, str] | None = None


class FragmentPatch(BaseModel):
    text: str | None = None
    speaker_role: str | None = None


@router.post("/files")
async def upload(project_id: int, file: UploadFile = File(...), audience: str = "", user=Depends(project_access(Role.ANALYST)),
                 s: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Файл більший за 10 МБ")
    try:
        return import_file(s, project_id, file.filename or "upload.txt", data, question_index(get_plan(s, project_id)), audience)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, f"Не вдалося прочитати файл: {exc}")


@router.post("/sheets")
def from_sheet(project_id: int, body: SheetIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        data = fetch_sheet_csv(body.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return import_file(s, project_id, "google_sheet.csv", data, question_index(get_plan(s, project_id)))


@router.get("/respondents")
def list_respondents(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return respondents(s, project_id)


@router.patch("/respondents/{respondent_id}")
def patch_respondent(project_id: int, respondent_id: int, body: RespondentPatch,
                     user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    if body.speaker_roles and any(v not in ("interviewer", "respondent") for v in body.speaker_roles.values()):
        raise HTTPException(422, "Роль може бути interviewer або respondent")
    try:
        update_respondent(s, project_id, respondent_id, body.transcript_verified, body.speaker_roles, body.audience)
    except KeyError:
        raise HTTPException(404, "Респондента не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}


@router.get("/people")
def get_people(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    """Хто ці люди для бренду. Самих відповідей тут немає."""
    return {**groups(s, project_id), "list": [{k: r[k] for k in ("id", "code", "source_type", "source_file", "audience")} for r in respondents(s, project_id)]}


@router.put("/people/audience")
def put_audience(project_id: int, body: AudienceIn, user=Depends(project_access(Role.FOUNDER)), s: Session = Depends(get_session)):
    try:
        return {"changed": set_audience(s, project_id, body.codes, body.audience)}
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/fragments")
def list_fragments(project_id: int, q: str | None = None, source_type: str | None = None, respondent: str | None = None,
                   user=Depends(project_access()), s: Session = Depends(get_session)):
    return fragments(s, project_id, q=q, source_type=source_type, respondent=respondent, limit=500)


@router.patch("/fragments/{fragment_id}")
def patch_fragment(project_id: int, fragment_id: int, body: FragmentPatch, user=Depends(project_access(Role.ANALYST)),
                   s: Session = Depends(get_session)):
    try:
        edit_fragment(s, project_id, fragment_id, body.text, body.speaker_role)
    except KeyError:
        raise HTTPException(404, "Фрагмент не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}


@router.delete("/respondents/{respondent_id}")
def remove_respondent(project_id: int, respondent_id: int, user=Depends(project_access(Role.ANALYST)),
                      s: Session = Depends(get_session)):
    try:
        delete_respondent(s, project_id, respondent_id)
    except KeyError:
        raise HTTPException(404, "Респондента не знайдено")
    return {"ok": True}


@router.get("/data-quality")
def get_quality(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return data_quality(s, project_id, question_index(get_plan(s, project_id)))
