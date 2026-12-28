from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.identity.api import current_user, project_ids_of
from app.modules.llm.infrastructure.repositories import LLMCallRepository
from app.shared.config import get_settings
from app.shared.db import get_session

router = APIRouter(prefix="/api/llm", tags=["llm"])


@router.get("/budget")
def budget(session: Session = Depends(get_session), user=Depends(current_user)):
    s = get_settings()
    repo = LLMCallRepository(session)
    spent = repo.spent_total()
    return {
        "mode": s.llm_mode,
        "spent_usd": round(spent, 4),
        "limit_usd": s.budget_project_usd,
        "run_limit_usd": s.budget_run_usd,
        "share": round(spent / s.budget_project_usd, 4),
        "alert": spent >= s.budget_project_usd * s.budget_alert_share,
        "by_task": [{"task": t, "calls": n, "cost_usd": round(c, 4)} for t, n, c in repo.by_task()],
    }


@router.get("/calls")
def calls(session: Session = Depends(get_session), user=Depends(current_user)):
    return [
        {
            "id": r.id, "task": r.task, "model": r.model, "effort": r.effort, "status": r.status,
            "input": r.input_tokens, "output": r.output_tokens, "cache_read": r.cache_read_tokens,
            "cache_write": r.cache_write_tokens, "cost_usd": round(r.cost_usd, 5), "at": r.created_at.isoformat(),
        }
        for r in LLMCallRepository(session).recent(project_ids_of(session, user.id))
    ]
