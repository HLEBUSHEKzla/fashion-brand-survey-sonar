import json

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.llm.api import get_gateway
from app.modules.survey_plan.domain.services import Finding, structural_findings
from app.modules.survey_plan.infrastructure.models import AuditFindingRow, CviRatingRow, SurveyPlanRow
from app.shared.prompts import load_prompt


class WordingIssue(BaseModel):
    question_id: str
    problem_code: str
    quote: str = Field(description="дослівний фрагмент питання")
    problem: str
    suggestion: str
    severity: str = Field(description="high | medium | low")


class AuditOut(BaseModel):
    issues: list[WordingIssue]
    insufficient_evidence: str | None = None


def save_plan(s: Session, project_id: int, plan: dict) -> None:
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    if row:
        row.plan = plan
    else:
        s.add(SurveyPlanRow(project_id=project_id, plan=plan))
    s.commit()


def get_plan(s: Session, project_id: int) -> dict | None:
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    return row.plan if row else None


def run_audit(s: Session, project_id: int, run_id: int | None = None) -> int:
    plan = get_plan(s, project_id)
    if not plan:
        raise ValueError("План опитування ще не завантажено")
    findings: list[Finding] = structural_findings(plan)

    system, version = load_prompt("survey_plan", "auditor")
    questions = [{k: q.get(k) for k in ("id", "text", "type", "options", "block")} for q in plan.get("questions", [])]
    user = (
        f"<plan>\n{json.dumps(questions, ensure_ascii=False, indent=1)}\n</plan>\n"
        "Перевір кожне питання за QAS-99 і поверни знайдені дефекти за схемою."
    )
    res = get_gateway().run(task="survey_plan.audit", system=system, user=user, schema=AuditOut,
                            effort="medium", max_tokens=12000, project_id=project_id, run_id=run_id)
    known = {q["id"]: q["text"] for q in plan.get("questions", [])}
    for i in res.parsed.issues:
        # цитата має реально бути в питанні, інакше знахідка відкидається
        if i.question_id in known and i.quote.strip(" «»\"") in known[i.question_id]:
            findings.append(Finding("wording", i.severity if i.severity in ("high", "medium", "low") else "low",
                                    i.problem, question_id=i.question_id, problem_code=i.problem_code,
                                    quote=i.quote, suggestion=i.suggestion, source="model"))

    s.execute(delete(AuditFindingRow).where(AuditFindingRow.project_id == project_id))
    s.add_all(AuditFindingRow(project_id=project_id, **f.__dict__) for f in findings)
    s.commit()
    return len(findings)


def add_cvi(s: Session, project_id: int, expert: str, ratings: dict[str, int]) -> None:
    s.execute(delete(CviRatingRow).where(CviRatingRow.project_id == project_id, CviRatingRow.expert == expert))
    s.add_all(CviRatingRow(project_id=project_id, expert=expert, question_id=q, rating=int(r))
              for q, r in ratings.items() if 1 <= int(r) <= 4)
    s.commit()
