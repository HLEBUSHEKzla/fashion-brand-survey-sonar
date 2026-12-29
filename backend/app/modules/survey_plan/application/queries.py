from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.methods.api import item_cvi, s_cvi_ave
from app.modules.projects.api import get_context
from app.modules.survey_plan.domain.starter import CHECKS, balance, missing_checks
from app.modules.survey_plan.infrastructure.models import AuditFindingRow, CviRatingRow, PlanVersionRow, SurveyPlanRow
from app.shared.events import answer

_SEV = {"high": 0, "medium": 1, "low": 2}


def checks(s: Session, project_id: int) -> dict:
    """Чого бракує анкеті: баланс минулого й майбутнього і перевірки, які можна додати одним натиском."""
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    plan = row.plan if row else None
    goods = get_context(s, project_id).goods
    return {"has_plan": bool(plan and plan.get("questions")), "balance": balance(plan), "hypotheses": (plan or {}).get("hypotheses", []),
            "add": [{"kind": k, "why": CHECKS[k]["why"], "text": CHECKS[k]["question"]["text"].format(goods=goods)} for k in missing_checks(plan)[:3]]}


def _facts(s: Session, payload: dict) -> dict:
    row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == payload["project_id"]))
    return balance(row.plan if row else None)


answer("JourneyFacts", _facts)


def audit(s: Session, project_id: int) -> dict:
    rows = list(s.scalars(select(AuditFindingRow).where(AuditFindingRow.project_id == project_id)))
    rows.sort(key=lambda r: (_SEV.get(r.severity, 3), r.question_id or r.goal_id or ""))
    findings = [
        {"id": r.id, "kind": r.kind, "severity": r.severity, "question_id": r.question_id, "goal_id": r.goal_id,
         "problem_code": r.problem_code, "problem": r.problem, "quote": r.quote, "suggestion": r.suggestion, "source": r.source,
         "status": r.status or "open", "resolution": r.resolution or ""}
        for r in rows
    ]
    plan_row = s.scalar(select(SurveyPlanRow).where(SurveyPlanRow.project_id == project_id))
    plan = plan_row.plan if plan_row else {}
    questions = plan.get("questions", [])
    coverage = [{"goal_id": g["id"], "text": g["text"],
                 "questions": [q["id"] for q in questions if g["id"] in (q.get("goal_ids") or [])]} for g in plan.get("goals", [])]
    return {"findings": findings, "cvi": cvi(s, project_id), "coverage": coverage,
            "orphan_questions": [q["id"] for q in questions if not q.get("goal_ids")]}


# Дефекти, через які відповідь відображає формулювання питання, а не думку людини
BIAS_CODES = {"ASSUMPTION_LEADING": "навідне питання", "ASSUMPTION_PRESUPPOSITION": "питання з припущенням"}


def biased_questions(s: Session, project_id: int) -> dict[str, str]:
    """id питання → чому відповіді на нього не можна рахувати доказом. Відхилені людиною знахідки не враховуються."""
    rows = s.scalars(select(AuditFindingRow).where(AuditFindingRow.project_id == project_id))
    return {r.question_id: BIAS_CODES[r.problem_code] for r in rows
            if r.question_id and r.problem_code in BIAS_CODES and r.status != "rejected"}


def plan_versions(s: Session, project_id: int) -> list[dict]:
    rows = s.scalars(select(PlanVersionRow).where(PlanVersionRow.project_id == project_id).order_by(PlanVersionRow.version.desc()))
    return [{"version": r.version, "author": r.author, "note": r.note, "created_at": r.created_at.isoformat(),
             "questions": len(r.plan.get("questions", []))} for r in rows]


def plan_version(s: Session, project_id: int, version: int) -> dict | None:
    row = s.scalar(select(PlanVersionRow).where(PlanVersionRow.project_id == project_id, PlanVersionRow.version == version))
    return row.plan if row else None


def cvi(s: Session, project_id: int) -> dict:
    by_q: dict[str, list[int]] = defaultdict(list)
    experts = set()
    for r in s.scalars(select(CviRatingRow).where(CviRatingRow.project_id == project_id)):
        by_q[r.question_id].append(r.rating)
        experts.add(r.expert)
    items = []
    enough = len(experts) >= 3  # методика вимагає щонайменше трьох експертів
    for q, ratings in sorted(by_q.items()):
        if enough and len(ratings) >= 3:
            it = item_cvi(ratings)
            items.append({"question_id": q, "ratings": ratings, "i_cvi": round(it.i_cvi, 3),
                          "kappa_star": round(it.kappa_star, 3), "passed": it.passed})
        else:
            items.append({"question_id": q, "ratings": ratings, "i_cvi": None, "kappa_star": None, "passed": None})
    full = [r for r in by_q.values() if len(r) >= 3]
    ave = round(s_cvi_ave(full), 3) if enough and full else None
    return {"experts": sorted(experts), "items": items, "s_cvi_ave": ave,
            "passed": ave is not None and ave >= 0.9 and len(experts) >= 3,
            "note": "Потрібно щонайменше 3 експерти. Поріг I-CVI 0,78, S-CVI/Ave 0,90 (Polit, Beck 2006)."}
