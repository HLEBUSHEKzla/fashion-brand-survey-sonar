"""Публічний фасад survey_plan."""
from app.modules.survey_plan.application.commands import (
    add_cvi,
    add_plan_check,
    draft_plan,
    get_plan,
    propose_hypothesis,
    resolve_finding,
    restore_version,
    run_audit,
    save_plan,
    set_importance,
    set_question_version,
)
from app.modules.survey_plan.application.queries import audit, biased_questions, checks, cvi, plan_version, plan_versions
from app.modules.survey_plan.domain.starter import BOUGHT, is_reaction, is_style

__all__ = ["draft_plan", "set_importance", "set_question_version", "add_plan_check", "propose_hypothesis", "checks", "BOUGHT", "is_reaction", "is_style",
           "save_plan", "get_plan", "run_audit", "add_cvi", "audit", "cvi", "question_index", "biased_questions",
           "resolve_finding", "restore_version", "plan_version", "plan_versions"]


def question_index(plan: dict | None) -> dict[str, dict]:
    return {q["id"]: q for q in (plan or {}).get("questions", [])}
