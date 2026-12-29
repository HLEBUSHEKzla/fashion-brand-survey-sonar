from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.finance.application import commands, plan, workbook
from app.modules.identity.api import Role, project_access
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/money", tags=["finance"])
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

Look = Depends(project_access())
Take = Depends(project_access(Role.FOUNDER))
Db = Depends(get_session)


class NumberIn(BaseModel):
    value: float | str | None = None
    bad: float | str | None = None
    good: float | str | None = None
    precision: str = "guess"
    source: str = Field(default="", max_length=300)


class ChannelsIn(BaseModel):
    channels: list[dict]


def _guard(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "Такого числа немає")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


def _file(data: bytes, name: str, kind: str) -> Response:
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("")
def get_money(project_id: int, user=Look, s: Session = Db):
    return commands.view(s, project_id)


@router.put("/numbers/{key}")
def put_number(project_id: int, key: str, body: NumberIn, user=Take, s: Session = Db):
    _guard(commands.save_number, s, project_id, key, body.model_dump())
    return commands.view(s, project_id)


@router.put("/channels")
def put_channels(project_id: int, body: ChannelsIn, user=Take, s: Session = Db):
    _guard(commands.save_channels, s, project_id, body.channels)
    return commands.view(s, project_id)


@router.get("/try")
def try_price(project_id: int, price: float, user=Look, s: Session = Db):
    """Повзунок ціни: що зміниться, без збереження."""
    row = commands.current(s, project_id)
    if price <= 0:
        raise HTTPException(422, "Ціна має бути більшою за нуль")
    got = commands.solved(row, price=price) if row else None
    if got is None:
        raise HTTPException(409, "Ще бракує чисел для рахунку")
    return got


@router.get("/plan")
def get_plan(project_id: int, user=Look, s: Session = Db):
    return plan.business_plan(s, project_id)


@router.get("/grant")
def get_grant(project_id: int, user=Look, s: Session = Db):
    return plan.grant(s, project_id)


@router.get("/plan.docx")
def get_plan_docx(project_id: int, user=Look, s: Session = Db):
    return _file(plan.plan_docx(s, project_id), "business-plan.docx", DOCX)


@router.get("/grant.docx")
def get_grant_docx(project_id: int, user=Look, s: Session = Db):
    return _file(plan.grant_docx(s, project_id), "grant.docx", DOCX)


@router.get("/model.xlsx")
def get_xlsx(project_id: int, user=Look, s: Session = Db):
    row = commands.current(s, project_id)
    if row is None:
        raise HTTPException(422, "Ще немає жодного числа")
    return _file(_guard(workbook.workbook, row), "money.xlsx", XLSX)
