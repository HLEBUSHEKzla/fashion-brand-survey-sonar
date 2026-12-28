import json
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.llm.api import get_gateway
from app.modules.survey_plan.domain.services import Finding, structural_findings
from app.modules.survey_plan.infrastructure.models import AuditFindingRow, CviRatingRow, PlanVersionRow, SurveyPlanRow
from app.shared.prompts import load_prompt


AUDIT_BATCH = 12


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


def save_plan(s: Session, project_id: int, plan: dict, author: str = "", note: str = "") -> None:
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    if row:
        row.plan = plan
    else:
        s.add(SurveyPlanRow(project_id=project_id, plan=plan))
    last = s.scalar(select(func.max(PlanVersionRow.version)).where(PlanVersionRow.project_id == project_id)) or 0
    s.add(PlanVersionRow(project_id=project_id, version=last + 1, plan=plan, author=author, note=note))
    s.commit()


def resolve_finding(s: Session, project_id: int, finding_id: int, status: str, reason: str, new_text: str | None, author: str) -> None:
    f = s.get(AuditFindingRow, finding_id)
    if f is None or f.project_id != project_id:
        raise KeyError(finding_id)
    if status not in ("open", "accepted", "rejected"):
        raise ValueError("Статус: open, accepted або rejected")
    if status == "rejected" and len(reason.strip()) < 5:
        raise ValueError("Поясніть, чому відхиляєте зауваження")
    if new_text and new_text.strip():
        if not f.question_id:
            raise ValueError("Це зауваження не стосується окремого питання")
        plan = json.loads(json.dumps(get_plan(s, project_id)))
        for q in plan["questions"]:
            if q["id"] == f.question_id:
                q["text"] = new_text.strip()
        save_plan(s, project_id, plan, author, f"правка {f.question_id} за аудитом")
    f.status, f.resolution = status, (new_text or reason or "").strip()
    s.commit()


def restore_version(s: Session, project_id: int, version: int, author: str) -> None:
    row = s.scalar(select(PlanVersionRow).where(PlanVersionRow.project_id == project_id, PlanVersionRow.version == version))
    if row is None:
        raise KeyError(version)
    save_plan(s, project_id, row.plan, author, f"відновлено версію {version}")


def get_plan(s: Session, project_id: int) -> dict | None:
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    return row.plan if row else None


def run_audit(s: Session, project_id: int, run_id: int | None = None) -> int:
    plan = get_plan(s, project_id)
    if not plan:
        raise ValueError("План опитування ще не завантажено")
    findings: list[Finding] = structural_findings(plan)

    system, version = load_prompt("survey_plan", "auditor")
    questions = [{k: q.get(k) for k in ("id", "text", "type", "options", "scale", "unit", "block") if q.get(k)} for q in plan.get("questions", [])]

    def check(start: int) -> list[WordingIssue]:
        # велика анкета не вміщується в одну відповідь моделі, тому частинами; попереднє питання — для контексту
        before = f"<previous_question>\n{questions[start - 1]['text']}\n</previous_question>\n" if start else ""
        user = (f"{before}<plan>\n{json.dumps(questions[start:start + AUDIT_BATCH], ensure_ascii=False, indent=1)}\n</plan>\n"
                "Перевір кожне питання за QAS-99 і поверни знайдені дефекти за схемою.")
        return get_gateway().run(task="survey_plan.audit", system=system, user=user, schema=AuditOut,
                                 effort="medium", max_tokens=12000, project_id=project_id, run_id=run_id).parsed.issues

    with ThreadPoolExecutor(max_workers=6) as pool:
        issues = [i for part in pool.map(check, range(0, len(questions), AUDIT_BATCH)) for i in part]
    known = {q["id"]: q["text"] for q in plan.get("questions", [])}
    for i in issues:
        # цитата має реально бути в питанні, інакше знахідка відкидається
        if i.question_id in known and i.quote.strip(" «»\"") in known[i.question_id]:
            findings.append(Finding("wording", i.severity if i.severity in ("high", "medium", "low") else "low",
                                    i.problem, question_id=i.question_id, problem_code=i.problem_code,
                                    quote=i.quote, suggestion=i.suggestion, source="model"))

    # відхилене людиною зауваження після повторного аудиту лишається відхиленим
    old = {(r.question_id, r.goal_id, r.problem_code, r.quote): r.resolution
           for r in s.scalars(select(AuditFindingRow).where(AuditFindingRow.project_id == project_id)) if r.status == "rejected"}
    s.execute(delete(AuditFindingRow).where(AuditFindingRow.project_id == project_id))
    for f in findings:
        key = (f.question_id, f.goal_id, f.problem_code, f.quote)
        s.add(AuditFindingRow(project_id=project_id, status="rejected" if key in old else "open",
                              resolution=old.get(key, ""), **f.__dict__))
    s.commit()
    return len(findings)


def add_cvi(s: Session, project_id: int, expert: str, ratings: dict[str, int]) -> None:
    s.execute(delete(CviRatingRow).where(CviRatingRow.project_id == project_id, CviRatingRow.expert == expert))
    s.add_all(CviRatingRow(project_id=project_id, expert=expert, question_id=q, rating=int(r))
              for q, r in ratings.items() if 1 <= int(r) <= 4)
    s.commit()
