"""Невеликі помічники для репозиторіїв модулів: заміна результатів етапу і читання списків."""
from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session


def replace_all(s: Session, model, project_id: int, rows: Iterable) -> None:
    """Перезапуск етапу замінює його попередні результати в межах проєкту."""
    s.execute(delete(model).where(model.project_id == project_id))
    s.add_all(list(rows))
    s.commit()


def list_rows(s: Session, model, project_id: int, order=None) -> list:
    q = select(model).where(model.project_id == project_id)
    q = q.order_by(order if order is not None else model.id)
    return list(s.scalars(q))
