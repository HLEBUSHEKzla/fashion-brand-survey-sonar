"""Мудборд: зображення з підписом. Файли лежать у базі, тож видаляються разом із проєктом."""
from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.modules.collection.application.items import find
from app.modules.collection.domain.cards import image_type
from app.modules.collection.infrastructure.models import ImageRow
from app.modules.methods.api import reference_sameness

MAX_BYTES, MAX_IMAGES, ON_BOARD = 4 * 1024 * 1024, 120, (8, 15)


def images_of(s: Session, project_id: int) -> list[ImageRow]:
    return list(s.scalars(select(ImageRow).options(defer(ImageRow.data)).where(ImageRow.project_id == project_id).order_by(ImageRow.id)))


def add_image(s: Session, project_id: int, data: bytes, caption: str = "", source: str = "", kind: str = "mood", item_id: int | None = None, user_id: int | None = None) -> ImageRow:
    media = image_type(data)
    if media is None:
        raise ValueError("Підходять зображення JPEG, PNG або WebP")
    if len(data) > MAX_BYTES:
        raise ValueError("Зображення більше за 4 МБ. Зменште його")
    if len(images_of(s, project_id)) >= MAX_IMAGES:
        raise ValueError(f"Уже {MAX_IMAGES} зображень. Залиште найважливіші")
    if item_id is not None:
        find(s, project_id, item_id)
    row = ImageRow(project_id=project_id, item_id=item_id, kind="sketch" if kind == "sketch" else "mood", caption=caption.strip()[:500], source=source.strip()[:120], archived=False, user_id=user_id, media=media, data=data)
    s.add(row)
    s.commit()
    return row


def get_image(s: Session, project_id: int, image_id: int) -> ImageRow:
    row = s.get(ImageRow, image_id)
    if row is None or row.project_id != project_id:
        raise KeyError(image_id)
    return row


def edit_image(s: Session, project_id: int, image_id: int, patch: dict) -> None:
    row = get_image(s, project_id, image_id)
    for k, size in (("caption", 500), ("source", 120)):
        if k in patch:
            setattr(row, k, patch[k].strip()[:size])
    if "archived" in patch:
        row.archived = bool(patch["archived"])
    s.commit()


def remove_image(s: Session, project_id: int, image_id: int) -> None:
    s.delete(get_image(s, project_id, image_id))
    s.commit()


def board(s: Session, project_id: int, user_id: int | None = None) -> dict:
    rows = [i for i in images_of(s, project_id)]
    mood = [i for i in rows if i.kind == "mood" and not i.archived]
    return {"images": [{"id": i.id, "kind": i.kind, "caption": i.caption, "source": i.source, "archived": i.archived, "item_id": i.item_id, "own": i.user_id == user_id} for i in rows],
            "on_board": len(mood), "wanted": ON_BOARD, "sameness": reference_sameness([i.source for i in mood])}
