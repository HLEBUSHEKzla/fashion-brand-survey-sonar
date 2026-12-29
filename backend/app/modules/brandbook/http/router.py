from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.brandbook.application import book, check, drafts, names, platform
from app.modules.identity.api import Role, project_access
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/book", tags=["brandbook"])
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

Look = Depends(project_access())
Take = Depends(project_access(Role.FOUNDER))
Db = Depends(get_session)


def _guard(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "Такого запису немає")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    meaning: str = Field(default="", max_length=2000)


class NamePatch(BaseModel):
    status: str | None = None
    meaning: str | None = Field(default=None, max_length=2000)


class NameCheckIn(BaseModel):
    result: str = ""
    note: str = Field(default="", max_length=1000)
    classes: str = Field(default="", max_length=100)


class HeardIn(BaseModel):
    who: str = Field(default="", max_length=40)
    words: str = Field(max_length=500)


class ScoreIn(BaseModel):
    points: dict[str, int]


class PortraitPatch(BaseModel):
    name: str | None = None
    situation: str | None = None
    drop: int | None = None
    guess: int | None = None
    add: dict | None = None


class TextIn(BaseModel):
    text: str = Field(min_length=3, max_length=12000)
    title: str = Field(default="", max_length=120)


@router.get("")
def get_book(project_id: int, view: str = "all", user=Look, s: Session = Db):
    if view not in book.VIEWS:
        raise HTTPException(404, "Такого вигляду книги немає")
    return book.book(s, project_id, view)


@router.get(".docx")
def get_docx(project_id: int, view: str = "all", page: str = "", user=Look, s: Session = Db):
    if view not in book.VIEWS or (page and page not in book.PAGES):
        raise HTTPException(404, "Такої сторінки немає")
    data = _guard(book.book_docx, s, project_id, view, page)
    return Response(data, media_type=DOCX, headers={"Content-Disposition": f'attachment; filename="brand-{page or view}.docx"'})


@router.get("/platform")
def get_platform(project_id: int, user=Look, s: Session = Db):
    return {"versions": [{"version": r.version, "text": r.text, "at": r.created_at.isoformat()} for r in platform.versions(s, project_id)], "rules": platform.rules(s, project_id),
            "prism": book.prism(s, project_id), "circle": book.circle(s, project_id)}


@router.get("/checks")
def get_checks(project_id: int, user=Look, s: Session = Db):
    return check.history(s, project_id)


@router.post("/checks")
def post_check(project_id: int, body: TextIn, user=Take, s: Session = Db):
    return _guard(check.check_text, s, project_id, body.text, body.title)


@router.get("/people")
def get_people(project_id: int, user=Look, s: Session = Db):
    return drafts.people(s, project_id)


@router.post("/people")
def post_people(project_id: int, user=Take, s: Session = Db):
    return _guard(drafts.build_people, s, project_id)


@router.patch("/people/{portrait_id}")
def patch_portrait(project_id: int, portrait_id: int, body: PortraitPatch, user=Take, s: Session = Db):
    return _guard(drafts.edit_portrait, s, project_id, portrait_id, body.model_dump(exclude_none=True))


@router.get("/doubts")
def get_doubts(project_id: int, user=Look, s: Session = Db):
    return drafts.doubts(s, project_id)


@router.get("/propositions")
def get_propositions(project_id: int, user=Look, s: Session = Db):
    return drafts.propositions(s, project_id)


@router.post("/propositions")
def post_propositions(project_id: int, user=Take, s: Session = Db):
    return _guard(drafts.build_propositions, s, project_id)


@router.get("/names")
def get_names(project_id: int, user=Look, s: Session = Db):
    return names.listing(s, project_id, user.id)


def _all(fn, s: Session, project_id: int, user_id: int, *args):
    _guard(fn, s, project_id, *args)
    return names.listing(s, project_id, user_id)


@router.post("/names")
def post_name(project_id: int, body: NameIn, user=Take, s: Session = Db):
    return _all(names.add, s, project_id, user.id, body.name, body.meaning, user.id)


@router.patch("/names/{name_id}")
def patch_name(project_id: int, name_id: int, body: NamePatch, user=Take, s: Session = Db):
    return _all(names.update, s, project_id, user.id, name_id, body.model_dump(exclude_none=True))


@router.put("/names/{name_id}/checks/{kind}")
def put_check(project_id: int, name_id: int, kind: str, body: NameCheckIn, user=Take, s: Session = Db):
    return _all(names.check, s, project_id, user.id, name_id, kind, body.result, body.note, body.classes)


@router.post("/names/{name_id}/heard")
def post_heard(project_id: int, name_id: int, body: HeardIn, user=Take, s: Session = Db):
    return _all(names.hear, s, project_id, user.id, name_id, body.who, body.words)


@router.put("/names/{name_id}/scores")
def put_scores(project_id: int, name_id: int, body: ScoreIn, user=Take, s: Session = Db):
    return _all(names.score, s, project_id, user.id, name_id, user.id, body.points)


@router.delete("/names/{name_id}")
def delete_name(project_id: int, name_id: int, user=Take, s: Session = Db):
    return _all(names.remove, s, project_id, user.id, name_id)
