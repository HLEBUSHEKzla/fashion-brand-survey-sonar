from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.coding.api import (
    add_code,
    add_coding,
    codebook,
    codings,
    delete_code,
    edit_code,
    gold,
    review_coding,
    save_gold,
)
from app.modules.identity.api import Role, project_access
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}", tags=["coding"])


class CodePatch(BaseModel):
    name: str | None = None
    definition: str | None = None
    include: str | None = None
    exclude: str | None = None
    example: str | None = None


class CodeIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    definition: str = Field(min_length=5)
    include: str = ""
    exclude: str = ""
    example: str = ""


class CodingIn(BaseModel):
    fragment: str
    code_id: str
    quote: str = Field(min_length=2)
    stance: str = "for"


class ReviewIn(BaseModel):
    review: str


class GoldIn(BaseModel):
    code_ids: list[str]


@router.get("/codebook")
def get_codebook(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return codebook(s, project_id)


@router.put("/codebook/codes/{code_id}")
def put_code(project_id: int, code_id: str, body: CodePatch, user=Depends(project_access(Role.ANALYST)),
             s: Session = Depends(get_session)):
    try:
        return edit_code(s, project_id, code_id, body.model_dump(exclude_none=True))
    except (KeyError, AttributeError):
        raise HTTPException(404, "Код не знайдено")


@router.get("/codings")
def get_codings(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return codings(s, project_id)


@router.post("/codebook/codes")
def post_code(project_id: int, body: CodeIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    return add_code(s, project_id, body.model_dump())


@router.delete("/codebook/codes/{code_id}")
def remove_code(project_id: int, code_id: str, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        delete_code(s, project_id, code_id)
    except KeyError:
        raise HTTPException(404, "Код не знайдено")
    return {"ok": True}


@router.post("/codings")
def post_coding(project_id: int, body: CodingIn, user=Depends(project_access(Role.ANALYST)), s: Session = Depends(get_session)):
    try:
        return {"id": add_coding(s, project_id, body.fragment, body.code_id, body.quote, body.stance)}
    except KeyError:
        raise HTTPException(404, "Фрагмент або код не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.patch("/codings/{coding_id}")
def patch_coding(project_id: int, coding_id: int, body: ReviewIn, user=Depends(project_access(Role.ANALYST)),
                 s: Session = Depends(get_session)):
    try:
        review_coding(s, project_id, coding_id, body.review)
    except KeyError:
        raise HTTPException(404, "Кодування не знайдено")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}


@router.get("/gold")
def get_gold(project_id: int, user=Depends(project_access()), s: Session = Depends(get_session)):
    return gold(s, project_id)


@router.put("/gold/{fragment}")
def put_gold(project_id: int, fragment: str, body: GoldIn, user=Depends(project_access(Role.ANALYST)),
             s: Session = Depends(get_session)):
    try:
        save_gold(s, project_id, fragment, body.code_ids, user.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}
