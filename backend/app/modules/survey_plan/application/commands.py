import json
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.llm.api import get_gateway
from app.modules.projects.api import get_context
from app.modules.survey_plan.domain.services import Finding, structural_findings
from app.modules.survey_plan.domain.starter import add_check, set_version, starter_plan
from app.modules.survey_plan.infrastructure.models import AuditFindingRow, CviRatingRow, PlanVersionRow, SurveyPlanRow
from app.shared.db import SessionLocal
from app.shared.events import subscribe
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

    system, version = load_prompt("survey_plan", "auditor", goods=get_context(s, project_id).goods)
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


# ---------- шлях створення бренду ----------

def draft_plan(s: Session, project_id: int, author: str = "") -> dict:
    """Чернетка анкети з припущень засновників. Уже складену анкету не замінює."""
    plan = get_plan(s, project_id) or {}
    if plan.get("questions"):
        raise ValueError("Анкета вже є. Її можна правити, а не починати спочатку")
    known = [h["text"] for h in plan.get("hypotheses", [])]
    fresh = starter_plan(get_context(s, project_id).goods, known)
    save_plan(s, project_id, fresh, author, "чернетка")
    return fresh


def add_plan_check(s: Session, project_id: int, kind: str, author: str = "") -> dict:
    plan = get_plan(s, project_id)
    if not plan or not plan.get("questions"):
        raise ValueError("Спершу складіть або завантажте анкету")
    plan = add_check(plan, kind, get_context(s, project_id).goods)
    save_plan(s, project_id, plan, author, "додано перевірку")
    return plan


def set_question_version(s: Session, project_id: int, question_id: str, text_b: str, author: str = "") -> dict:
    plan = set_version(get_plan(s, project_id) or {}, question_id, text_b)
    save_plan(s, project_id, plan, author, "друга версія запитання" if text_b.strip() else "другу версію запитання прибрано")
    return plan


def propose_hypothesis(s: Session, project_id: int, text: str, note: str = "") -> bool:
    """Те, що команда вирішила перевірити, стає гіпотезою плану. Повтор не додається."""
    plan = json.loads(json.dumps(get_plan(s, project_id) or {"title": "", "goals": [], "hypotheses": [], "questions": []}))
    hyps = plan.setdefault("hypotheses", [])
    if not text.strip() or any(h["text"].strip().lower() == text.strip().lower() for h in hyps):
        return False
    n, used = len(hyps) + 1, {h["id"] for h in hyps}
    while f"H{n}" in used:
        n += 1
    hyps.append({"id": f"H{n}", "goal_id": "", "text": text.strip(), "from": note})
    save_plan(s, project_id, plan, "", f"гіпотеза із зустрічі: {note}" if note else "гіпотеза із зустрічі")
    return True


def _on_hypothesis(p: dict) -> None:
    with SessionLocal() as s:
        propose_hypothesis(s, p["project_id"], p["text"], p.get("topic", ""))


subscribe("HypothesisProposed", _on_hypothesis)


def set_importance(s: Session, project_id: int, hypothesis_id: str, importance: int | None = None, wrong_if: str | None = None) -> None:
    """Наскільки все зламається, якщо припущення хибне (1 — майже ні, 3 — ідея впаде), і яка відповідь людей довела б, що воно хибне."""
    if importance not in (1, 2, 3, None):
        raise ValueError("Важливість: 1, 2 або 3")
    plan = json.loads(json.dumps(get_plan(s, project_id) or {}))
    h = next((h for h in plan.get("hypotheses", []) if h["id"] == hypothesis_id), None)
    if h is None:
        raise KeyError(hypothesis_id)
    if importance is not None:
        h["importance"] = importance
    if wrong_if is not None:
        h["wrong_if"] = wrong_if.strip()[:500]
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    row.plan = plan  # нової версії анкети це не варте
    s.commit()
