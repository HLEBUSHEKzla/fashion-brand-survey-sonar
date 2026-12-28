"""Публічний фасад projects."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modules.projects.infrastructure.models import ProjectRow, WaveRow


@dataclass(frozen=True)
class ProjectContext:
    id: int
    name: str
    brand_dna: str
    research_goals: str


def get_context(s: Session, project_id: int) -> ProjectContext:
    p = s.get(ProjectRow, project_id)
    if p is None:
        raise KeyError(project_id)
    return ProjectContext(p.id, p.name, p.brand_dna or "", p.research_goals or "")


def create_project(s: Session, name: str, description: str = "") -> ProjectRow:
    p = ProjectRow(name=name, description=description)
    s.add(p)
    s.commit()
    s.add(WaveRow(project_id=p.id, number=1, name="Перша хвиля"))
    s.commit()
    return p


def set_brand(s: Session, project_id: int, brand_dna: str, research_goals: str) -> None:
    p = s.get(ProjectRow, project_id)
    p.brand_dna, p.research_goals = brand_dna, research_goals
    s.commit()
