"""Хто бере участь і які кроки бачить саме цей проєкт."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.api import Role, members
from app.modules.journey.domain.template import Step
from app.modules.journey.infrastructure.models import AnswerRow, SheetRow
from app.modules.journey.infrastructure.templates import all_packs, category_pack, steps_with
from app.modules.projects.api import get_context

HOSTS = (Role.OWNER.value, Role.ANALYST.value)
FOUNDERS = (Role.OWNER.value, Role.FOUNDER.value)
ORDINALS = ["Перший", "Другий", "Третій", "Четвертий", "П'ятий", "Шостий", "Сьомий", "Восьмий"]


def read_sheet(s: Session, project_id: int, key: str):
    return s.scalar(select(SheetRow).where(SheetRow.project_id == project_id, SheetRow.key == key))


def pack_ids(s: Session, project_id: int, chosen: bool = True) -> tuple[str, ...]:
    """Набори запитань: один за категорією, решту команда вмикає сама."""
    auto = category_pack(get_context(s, project_id).category)
    row = read_sheet(s, project_id, "_packs") if chosen else None
    picked = [i for i in (row.data.get("ids", []) if row else []) if i in all_packs()]
    return tuple(dict.fromkeys(([auto] if auto else []) + picked))


def project_steps(s: Session, project_id: int) -> dict[int, Step]:
    return steps_with(pack_ids(s, project_id))


def participants(s: Session, project_id: int) -> list[dict]:
    """Засновники і всі, хто вже відповідав. Порядок сталий: від нього залежить, хто «Перший»."""
    answered = set(s.scalars(select(AnswerRow.user_id).where(AnswerRow.project_id == project_id, AnswerRow.sent.is_(True))))
    rows = [m for m in members(s, project_id) if m["role"] in FOUNDERS or m["user_id"] in answered]
    rows.sort(key=lambda m: m["user_id"])
    return [{"user_id": m["user_id"], "name": m["name"], "label": ORDINALS[i] if i < len(ORDINALS) else f"Учасник {i + 1}",
             "host": m["role"] in HOSTS} for i, m in enumerate(rows)]


def is_host(s: Session, project_id: int, user_id: int) -> bool:
    return any(m["user_id"] == user_id and m["role"] in HOSTS for m in members(s, project_id))
