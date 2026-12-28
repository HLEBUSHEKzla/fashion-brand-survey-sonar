"""Публічний фасад survey_plan."""
from app.modules.survey_plan.application.commands import (
    add_cvi,
    get_plan,
    resolve_finding,
    restore_version,
    run_audit,
    save_plan,
)
from app.modules.survey_plan.application.queries import audit, biased_questions, cvi, plan_version, plan_versions

__all__ = ["save_plan", "get_plan", "run_audit", "add_cvi", "audit", "cvi", "question_index", "biased_questions",
           "resolve_finding", "restore_version", "plan_version", "plan_versions"]


def question_index(plan: dict | None) -> dict[str, dict]:
    return {q["id"]: q for q in (plan or {}).get("questions", [])}
