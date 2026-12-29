from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.collection.application import board, items, needs, ordered, papers, path_facts, reviews, sales, trials
from app.modules.collection.domain import cards
from app.modules.identity.api import Role, project_access
from app.modules.methods.api import batch_quantity
from app.shared.db import get_session

router = APIRouter(prefix="/api/projects/{project_id}/collection", tags=["collection"])
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

Look = Depends(project_access())
Take = Depends(project_access(Role.FOUNDER))
Db = Depends(get_session)


def _guard(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except KeyError:
        raise HTTPException(404, "Такого запису немає")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class ItemIn(BaseModel):
    name: str = Field(max_length=120)
    role: str = "base"
    about: str = Field(default="", max_length=2000)


class ItemPatch(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    role: str | None = None
    ours: str | None = Field(default=None, max_length=2000)
    card: dict | None = None
    numbers: dict | None = None
    after: str | None = None


class VerdictIn(BaseModel):
    verdict: str
    reason: str = Field(default="", max_length=2000)


class RoundIn(BaseModel):
    what: str = Field(max_length=500)
    spent: float | str | None = None


class WornIn(BaseModel):
    who: str = ""
    audience: str
    days: float | str | None = None
    note: str = Field(default="", max_length=1000)


class TestIn(BaseModel):
    name: str = Field(max_length=160)
    threshold: str = Field(default="", max_length=500)
    must: bool = False


class ThresholdIn(BaseModel):
    threshold: str = Field(max_length=500)
    must: bool | None = None
    why: str = Field(default="", max_length=500)


class ResultIn(BaseModel):
    result: str = Field(default="", max_length=1000)
    passed: bool | None = None


class LinkIn(BaseModel):
    item_id: int
    need: str
    strength: int
    value: str = ""


class ImagePatch(BaseModel):
    caption: str | None = None
    source: str | None = None
    archived: bool | None = None


class ReviewIn(BaseModel):
    text: str = Field(max_length=20000)
    about: str = Field(default="", max_length=120)


def _all(s: Session, project_id: int, user_id: int | None = None) -> dict:
    return {"items": [items.out(i) for i in items.items_of(s, project_id, dropped=True)], "totals": items.totals(s, project_id), "roles": cards.ROLES, "role_help": cards.ROLE_HELP, "verdicts": cards.VERDICTS, "after": cards.AFTER,
            "fields": {"texts": cards.TEXTS, "choices": cards.CHOICES, "ticks": cards.TICKS, "amounts": cards.AMOUNTS}, "min_batch": items.min_batch(s, project_id), "sizes": needs.size_hint(s, project_id), "season": items.season(s, project_id), "ideas": items.noted(s, project_id), "board": board.board(s, project_id, user_id)}


@router.get("")
def get_all(project_id: int, user=Look, s: Session = Db):
    return _all(s, project_id, user.id)


@router.post("/items")
def post_item(project_id: int, body: ItemIn, user=Take, s: Session = Db):
    _guard(items.add, s, project_id, body.name, body.role, body.about)
    return _all(s, project_id, user.id)


@router.patch("/items/{item_id}")
def patch_item(project_id: int, item_id: int, body: ItemPatch, user=Take, s: Session = Db):
    _guard(items.update, s, project_id, item_id, body.model_dump(exclude_none=True))
    return _all(s, project_id, user.id)


@router.delete("/items/{item_id}")
def delete_item(project_id: int, item_id: int, user=Take, s: Session = Db):
    _guard(items.remove, s, project_id, item_id)
    return _all(s, project_id, user.id)


@router.put("/items/{item_id}/verdict")
def put_verdict(project_id: int, item_id: int, body: VerdictIn, user=Take, s: Session = Db):
    _guard(items.decide, s, project_id, item_id, body.verdict, body.reason)
    return _all(s, project_id, user.id)


@router.post("/items/{item_id}/rounds")
def post_round(project_id: int, item_id: int, body: RoundIn, user=Take, s: Session = Db):
    return items.out(_guard(items.add_round, s, project_id, item_id, body.what, body.spent))


@router.post("/items/{item_id}/worn")
def post_worn(project_id: int, item_id: int, body: WornIn, user=Take, s: Session = Db):
    return items.out(_guard(items.add_worn, s, project_id, item_id, body.who, body.audience, body.days, body.note))


@router.delete("/items/{item_id}/{kind}/{at}")
def delete_entry(project_id: int, item_id: int, kind: str, at: int, user=Take, s: Session = Db):
    return items.out(_guard(items.cut_entry, s, project_id, item_id, kind, at))


@router.put("/items/{item_id}/demand")
def put_demand(project_id: int, item_id: int, body: dict, user=Take, s: Session = Db):
    return items.out(_guard(trials.save_demand, s, project_id, item_id, body))


@router.get("/items/{item_id}/why")
def get_why(project_id: int, item_id: int, user=Look, s: Session = Db):
    return _guard(needs.why, s, project_id, item_id)


@router.get("/items/{item_id}/quantity")
def get_quantity(project_id: int, item_id: int, expect: float, spread: float, leftover: float = 0, user=Look, s: Session = Db):
    """Кількість за ціною помилки: недошити шкода прибутку, перешити шкода собівартості."""
    row = _guard(items.find, s, project_id, item_id)
    plan = items.agreed_plan(s, project_id)
    got = items.solved(plan) if plan else None
    cost = items.best_cost(row) or (got["cost"] if got else None)
    if not cost or not got:
        raise HTTPException(409, "Спершу потрібні собівартість і ціна")
    if min(expect, spread, leftover) < 0:
        raise HTTPException(422, "Числа не можуть бути від'ємними")
    keep = (row.numbers.get("price") or got["price"]) * got["net"] / got["price"] - cost
    r = batch_quantity(keep, cost - leftover, expect, spread)
    return {"units": r["units"] if r else None, "ratio": r["ratio"] if r else None, "lose_short": keep, "lose_extra": cost - leftover, "min_batch": items.min_batch(s, project_id)}


@router.post("/items/{item_id}/tests")
def post_test(project_id: int, item_id: int, body: TestIn, user=Take, s: Session = Db):
    _guard(trials.add_test, s, project_id, item_id, body.name, body.threshold, body.must)
    return trials.samples(s, project_id, user.id)


@router.post("/items/{item_id}/tests/usual")
def post_usual(project_id: int, item_id: int, user=Take, s: Session = Db):
    _guard(trials.add_usual, s, project_id, item_id)
    return trials.samples(s, project_id, user.id)


@router.put("/tests/{test_id}/threshold")
def put_threshold(project_id: int, test_id: int, body: ThresholdIn, user=Take, s: Session = Db):
    _guard(trials.set_threshold, s, project_id, test_id, body.threshold, body.must, body.why)
    return trials.samples(s, project_id, user.id)


@router.put("/tests/{test_id}/result")
def put_result(project_id: int, test_id: int, body: ResultIn, user=Take, s: Session = Db):
    _guard(trials.set_result, s, project_id, test_id, body.result, body.passed)
    return trials.samples(s, project_id, user.id)


@router.delete("/tests/{test_id}")
def delete_test(project_id: int, test_id: int, user=Take, s: Session = Db):
    _guard(trials.remove_test, s, project_id, test_id)
    return trials.samples(s, project_id, user.id)


@router.get("/samples")
def get_samples(project_id: int, user=Look, s: Session = Db):
    rows = items.items_of(s, project_id)
    return {"samples": trials.samples(s, project_id, user.id), "fivefold": items.fivefold(s, project_id), "how": trials.HOW, "saw": trials.SAW, "half": path_facts._half(s, project_id, rows), "tests_usual": items.test_ideas(s, project_id)}


@router.get("/needs")
def get_needs(project_id: int, user=Look, s: Session = Db):
    return needs.matrix(s, project_id)


@router.put("/needs")
def put_need(project_id: int, body: LinkIn, user=Take, s: Session = Db):
    _guard(needs.link, s, project_id, body.item_id, body.need, body.strength, body.value)
    return needs.matrix(s, project_id)


@router.get("/combos")
def get_combos(project_id: int, seed: int | None = None, user=Look, s: Session = Db):
    return needs.combos(s, project_id, seed)


@router.post("/images")
async def post_image(project_id: int, file: UploadFile = File(...), caption: str = Form(""), source: str = Form(""), kind: str = Form("mood"), item_id: int | None = Form(None), user=Take, s: Session = Db):
    data = await file.read(board.MAX_BYTES + 1)
    _guard(board.add_image, s, project_id, data, caption, source, kind, item_id, user.id)
    return board.board(s, project_id, user.id)


@router.get("/images/{image_id}")
def get_image(project_id: int, image_id: int, user=Look, s: Session = Db):
    row = _guard(board.get_image, s, project_id, image_id)
    return Response(row.data, media_type=row.media, headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.patch("/images/{image_id}")
def patch_image(project_id: int, image_id: int, body: ImagePatch, user=Take, s: Session = Db):
    _guard(board.edit_image, s, project_id, image_id, body.model_dump(exclude_none=True))
    return board.board(s, project_id, user.id)


@router.delete("/images/{image_id}")
def delete_image(project_id: int, image_id: int, user=Take, s: Session = Db):
    _guard(board.remove_image, s, project_id, image_id)
    return board.board(s, project_id, user.id)


@router.get("/sales")
def get_sales(project_id: int, user=Look, s: Session = Db):
    return sales.view(s, project_id)


@router.post("/sales")
async def post_sales(project_id: int, file: UploadFile = File(...), day: str = Form(""), season_weeks: str = Form(""), buyers: str = Form(""), repeat: str = Form(""), asked_for: str = Form(""), user=Take, s: Session = Db):
    data = await file.read(board.MAX_BYTES + 1)
    if len(data) > board.MAX_BYTES:
        raise HTTPException(413, "Таблиця більша за 4 МБ")
    got = _guard(sales.import_sales, s, project_id, data, file.filename or "", day, season_weeks, buyers, repeat, asked_for)
    return {**sales.view(s, project_id), "import": got}


@router.delete("/sales/{snapshot_id}")
def delete_sales(project_id: int, snapshot_id: int, user=Take, s: Session = Db):
    _guard(sales.remove, s, project_id, snapshot_id)
    return sales.view(s, project_id)


@router.get("/ordered")
def get_ordered(project_id: int, user=Look, s: Session = Db):
    """Сторінка «Партія замовлена». Поки рішення немає, ready = false."""
    return ordered.ordered(s, project_id)


@router.get("/reviews")
def get_reviews(project_id: int, user=Look, s: Session = Db):
    return reviews.view(s, project_id)


@router.post("/reviews")
def post_reviews(project_id: int, body: ReviewIn, user=Take, s: Session = Db):
    _guard(reviews.add, s, project_id, body.text, body.about, user.id)
    return reviews.view(s, project_id)


@router.delete("/reviews/{at}")
def delete_review(project_id: int, at: int, user=Take, s: Session = Db):
    _guard(reviews.remove, s, project_id, at, user.id)
    return reviews.view(s, project_id)


@router.get("/spec.docx")
def get_spec(project_id: int, user=Look, s: Session = Db):
    return Response(_guard(papers.spec_docx, s, project_id), media_type=DOCX, headers={"Content-Disposition": 'attachment; filename="samples.docx"'})


@router.get("/matrix.xlsx")
def get_matrix(project_id: int, user=Look, s: Session = Db):
    return Response(_guard(papers.matrix_xlsx, s, project_id), media_type=XLSX, headers={"Content-Disposition": 'attachment; filename="matrix.xlsx"'})
