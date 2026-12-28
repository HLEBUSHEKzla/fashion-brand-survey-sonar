from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.llm.infrastructure.models import LLMCallRow


class LLMCallRepository:
    def __init__(self, session: Session):
        self.s = session

    def add(self, row: LLMCallRow) -> None:
        self.s.add(row)
        self.s.commit()

    def spent_total(self) -> float:
        return float(self.s.scalar(select(func.coalesce(func.sum(LLMCallRow.cost_usd), 0.0))) or 0.0)

    def spent_run(self, run_id: int) -> float:
        q = select(func.coalesce(func.sum(LLMCallRow.cost_usd), 0.0)).where(LLMCallRow.run_id == run_id)
        return float(self.s.scalar(q) or 0.0)

    def recent(self, project_ids: list[int], limit: int = 100) -> list[LLMCallRow]:
        return list(self.s.scalars(select(LLMCallRow).where(LLMCallRow.project_id.in_(project_ids)).order_by(LLMCallRow.id.desc()).limit(limit)))

    def by_task(self) -> list[tuple[str, int, float]]:
        q = select(LLMCallRow.task, func.count(), func.sum(LLMCallRow.cost_usd)).group_by(LLMCallRow.task)
        return [(t, int(n), float(c or 0)) for t, n, c in self.s.execute(q)]
