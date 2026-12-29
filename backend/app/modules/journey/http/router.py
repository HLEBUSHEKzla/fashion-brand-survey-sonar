from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, project_access
from app.modules.journey.application import answers, decisions, forecasts, grounds, hints, materials, meetings, sheets, state
from app.modules.journey.application.setup import pack_ids
from app.modules.journey.infrastructure.templates import all_packs
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/journey", tags=["journey"])
MAX_FILE = 20 * 1024 * 1024

Look = Depends(project_access())
Take = Depends(project_access(Role.FOUNDER))
Lead = Depends(project_access(Role.ANALYST))
Db = Depends(get_session)


def _guard(fn, *args):
    """Однакові відповіді на помилки: немає такого, не можна, не так заповнено."""
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "Такого запису немає")
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except decisions.NotYet as exc:
        raise HTTPException(409, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class AnswerIn(BaseModel):
    text: str | None = Field(default=None, max_length=8000)
    value: Any = None
    unknown: bool | None = None


class OpenIn(BaseModel):
    opened: bool


class MoveIn(BaseModel):
    position: int


class MeetingIn(BaseModel):
    topic: str = ""
    again: bool = False  # порівняти ще раз те, що змінилося під час зустрічі


class OpinionIn(BaseModel):
    text: str = Field(max_length=4000)
    option: str = ""


class DecisionIn(BaseModel):
    outcome: str
    statement: str = Field(default="", max_length=8000)
    option: str = ""
    reason: str = Field(default="", max_length=4000)
    ground: str | None = None


class ReasonIn(BaseModel):
    reason: str = Field(max_length=2000)


class DismissIn(ReasonIn):
    meeting: bool = False  # відхиляють на спільному екрані


class SheetIn(BaseModel):
    data: Any


class PacksIn(BaseModel):
    ids: list[str]


class OutcomeIn(BaseModel):
    came_true: bool | None
    happened: str = ""


@router.get("")
def get_path(project_id: int, user=Look, s: Session = Db):
    return state.overview(s, project_id, user.id)


@router.get("/map")
def get_map(project_id: int, user=Look, s: Session = Db):
    return state.whole_path(s, project_id, user.id)


@router.get("/steps/{n}")
def get_step(project_id: int, n: int, user=Look, s: Session = Db):
    return _guard(state.step_view, s, project_id, n, user.id)


@router.get("/steps/{n}/prepare")
def get_prepare(project_id: int, n: int, user=Look, s: Session = Db):
    return _guard(answers.prepare, s, project_id, n, user.id)


@router.put("/steps/{n}/answers/{question_id}")
def put_answer(project_id: int, n: int, question_id: str, body: AnswerIn, user=Take, s: Session = Db):
    patch = body.model_dump(exclude_unset=True)
    if patch.get("text", "") is None:
        patch["text"] = ""
    return _guard(answers.save, s, project_id, n, question_id, user.id, patch)


@router.post("/steps/{n}/answers/send")
def post_send(project_id: int, n: int, user=Take, s: Session = Db):
    return _guard(answers.send, s, project_id, n, user.id)


@router.post("/steps/{n}/clarify")
def post_clarify(project_id: int, n: int, user=Take, s: Session = Db):
    return {"items": _guard(answers.clarify, s, project_id, n, user.id)}


@router.post("/answers/{question_id}/open")
def post_open(project_id: int, question_id: str, body: OpenIn, user=Take, s: Session = Db):
    return _guard(answers.open_private, s, project_id, question_id, user.id, body.opened)


@router.post("/steps/{n}/materials")
async def post_materials(project_id: int, n: int, file: UploadFile, user=Take, s: Session = Db):
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Файл більший за 20 МБ")
    return {"matches": _guard(materials.suggest, s, project_id, n, user.id, file.filename or "", data)}


def _meeting(s: Session, project_id: int, n: int, user_id: int) -> dict:
    if (found := _guard(meetings.view, s, project_id, n, user_id)) is None:
        raise HTTPException(404, "Зустріч ще не починали")
    return found


@router.post("/steps/{n}/meeting")
def post_meeting(project_id: int, n: int, body: MeetingIn | None = None, user=Take, s: Session = Db):
    """Починає зустріч. Завершену відкриває знову на вказаній темі."""
    body = body or MeetingIn()
    _guard(meetings.enter, s, project_id, n, user.id)
    _guard(meetings.start, s, project_id, n, body.topic, body.again)
    return _meeting(s, project_id, n, user.id)


@router.get("/steps/{n}/meeting")
def get_meeting(project_id: int, n: int, user=Look, s: Session = Db):
    return _meeting(s, project_id, n, user.id)


@router.post("/steps/{n}/meeting/move")
def post_move(project_id: int, n: int, body: MoveIn, user=Take, s: Session = Db):
    _guard(meetings.enter, s, project_id, n, user.id)
    _guard(meetings.move, s, project_id, n, body.position)
    return _meeting(s, project_id, n, user.id)


@router.post("/steps/{n}/meeting/close")
def post_close(project_id: int, n: int, user=Take, s: Session = Db):
    _guard(meetings.close, s, project_id, n)
    return meetings.summary(s, project_id, n)


@router.post("/steps/{n}/topics/{topic_id}/opinion")
def post_opinion(project_id: int, n: int, topic_id: str, body: OpinionIn, user=Take, s: Session = Db):
    _guard(meetings.give_opinion, s, project_id, n, topic_id, user.id, body.text, body.option)
    return meetings.view(s, project_id, n, user.id) if answers.may_see(s, project_id, answers.step_of(s, project_id, n), user.id) else None


@router.post("/steps/{n}/topics/{topic_id}/objections")
def post_objections(project_id: int, n: int, topic_id: str, user=Take, s: Session = Db):
    _guard(meetings.enter, s, project_id, n, user.id)
    return {"objections": _guard(meetings.object_to, s, project_id, n, topic_id)}


@router.post("/steps/{n}/topics/{topic_id}/decide")
def post_decision(project_id: int, n: int, topic_id: str, body: DecisionIn, user=Take, s: Session = Db):
    stops = hints.stops_for(s, project_id, n, topic_id, body.statement.strip()) if body.outcome == "agreed" else []
    topic = _guard(answers.step_of, s, project_id, n).topic(topic_id)
    stands = _guard(grounds.choose, s, project_id, topic, body.outcome, body.ground) if topic else {}
    heard = {"objections": meetings.objections_to(s, project_id, n, topic_id)}  # заперечення лишаються поруч із рішенням
    made = _guard(decisions.decide, s, project_id, n, topic_id, user.id, {**body.model_dump(), **stands, **heard}, stops)
    return {**made, "stops": hints.stops_for(s, project_id, n, topic_id) if body.outcome == "agreed" else []}


@router.get("/steps/{n}/topics/{topic_id}/history")
def get_history(project_id: int, n: int, topic_id: str, user=Look, s: Session = Db):
    return decisions.history(s, project_id, topic_id)


@router.post("/decisions/{decision_id}/keep")
def post_keep(project_id: int, decision_id: int, body: ReasonIn, user=Take, s: Session = Db):
    return _guard(decisions.keep, s, project_id, decision_id, user.id, body.reason)


@router.post("/decisions/{decision_id}/still")
def post_still(project_id: int, decision_id: int, user=Take, s: Session = Db):
    """«Досі подобається?» — так."""
    return _guard(decisions.still_like, s, project_id, decision_id, user.id)


@router.get("/steps/{n}/summary")
def get_summary(project_id: int, n: int, user=Look, s: Session = Db):
    return _guard(meetings.summary, s, project_id, n)


@router.post("/steps/{n}/hints/check")
def post_check(project_id: int, n: int, user=Take, s: Session = Db):
    _guard(answers.step_of, s, project_id, n)
    return hints.check_with_model(s, project_id, n, user.id)


@router.post("/steps/{n}/hints/{code}/dismiss")
def post_dismiss(project_id: int, n: int, code: str, body: DismissIn, user=Take, s: Session = Db):
    if body.meeting:
        _guard(meetings.enter, s, project_id, n, user.id)
    _guard(hints.dismiss, s, project_id, n, code, user.id, body.reason, body.meeting)
    return {"ok": True}


@router.post("/steps/{n}/hints/{code}/seen")
def post_seen(project_id: int, n: int, code: str, user=Take, s: Session = Db):
    _guard(hints.acknowledge, s, project_id, n, code, user.id)
    return {"ok": True}


@router.get("/hints/dismissed")
def get_dismissed(project_id: int, user=Lead, s: Session = Db):
    return hints.rejected_share(s, project_id)


@router.get("/sheets/{key}")
def get_sheet(project_id: int, key: str, user=Look, s: Session = Db):
    return _guard(sheets.view, s, project_id, key)


@router.put("/sheets/{key}")
def put_sheet(project_id: int, key: str, body: SheetIn, user=Take, s: Session = Db):
    return _guard(sheets.put, s, project_id, key, body.data, user.id)


@router.get("/open-questions")
def get_open(project_id: int, user=Look, s: Session = Db):
    return answers.open_questions(s, project_id, viewer_id=user.id)


@router.get("/forecasts")
def get_forecasts(project_id: int, user=Look, s: Session = Db):
    # чужий прогноз до результатів не показуємо, поки людина не дала свого
    made = state.forecast_made(s, project_id, user.id)
    return {"items": [f for f in forecasts.listing(s, project_id) if made or f["user_id"] == user.id], "accuracy": forecasts.accuracy(s, project_id)}


@router.post("/forecasts/{forecast_id}")
def post_forecast(project_id: int, forecast_id: int, body: OutcomeIn, user=Take, s: Session = Db):
    _guard(forecasts.settle, s, project_id, forecast_id, body.came_true, body.happened)
    return {"ok": True}


@router.get("/packs")
def get_packs(project_id: int, user=Look, s: Session = Db):
    active, auto = pack_ids(s, project_id), pack_ids(s, project_id, chosen=False)
    return [{"id": p.id, "title": p.title, "kind": p.kind, "active": p.id in active, "auto": p.id in auto, "steps": sorted({x.step for x in [*p.questions, *p.hints]})} for p in all_packs().values()]


@router.put("/packs")
def put_packs(project_id: int, body: PacksIn, user=Take, s: Session = Db):
    _guard(sheets.choose_packs, s, project_id, body.ids, user.id)
    return get_packs(project_id, user, s)
