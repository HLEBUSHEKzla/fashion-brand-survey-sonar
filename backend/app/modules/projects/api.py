"""Публічний фасад projects."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.shared.db import Base
from app.shared.events import publish

from app.modules.projects.infrastructure.models import ProjectRow, WaveRow


@dataclass(frozen=True)
class ProjectContext:
    id: int
    name: str
    brand_dna: str
    research_goals: str
    category: str = ""

    @property
    def goods(self) -> str:
        """Товар для промптів. Доки категорію не вказано, говоримо загально."""
        return self.category or "товар цього бренду"


def get_context(s: Session, project_id: int) -> ProjectContext:
    p = s.get(ProjectRow, project_id)
    if p is None:
        raise KeyError(project_id)
    return ProjectContext(p.id, p.name, p.platform or p.brand_dna or "", p.research_goals or "", (p.category or "").strip())


def set_platform(s: Session, project_id: int, text: str) -> None:
    """Затверджена платформа. Далі саме її бачать усі промпти замість чернетки ДНК."""
    s.get(ProjectRow, project_id).platform = text
    s.commit()


def create_project(s: Session, name: str, description: str = "", category: str = "") -> ProjectRow:
    p = ProjectRow(name=name, description=description, category=category)
    s.add(p)
    s.commit()
    s.add(WaveRow(project_id=p.id, number=1, name="Перша хвиля"))
    s.commit()
    return p


def set_brand(s: Session, project_id: int, brand_dna: str, research_goals: str, category: str | None = None) -> None:
    p = s.get(ProjectRow, project_id)
    p.brand_dna, p.research_goals = brand_dna, research_goals
    p.category = p.category if category is None else category
    s.commit()


# Витрати лишаються і після видалення проєкту: ліміт бюджету спільний
_KEEP = {"llm_calls"}


def delete_project(s: Session, project_id: int) -> None:
    """Видаляє дані проєкту з усіх таблиць, де є project_id."""
    publish(s, "ProjectDeleting", {"project_id": project_id})
    for table in reversed(Base.metadata.sorted_tables):
        if "project_id" in table.c and table.name not in _KEEP:
            s.execute(table.delete().where(table.c.project_id == project_id))
    s.delete(s.get(ProjectRow, project_id))
    s.commit()
