from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.methods.api import item_cvi, s_cvi_ave
from app.modules.survey_plan.infrastructure.models import AuditFindingRow, CviRatingRow

_SEV = {"high": 0, "medium": 1, "low": 2}


def audit(s: Session, project_id: int) -> dict:
    rows = list(s.scalars(select(AuditFindingRow).where(AuditFindingRow.project_id == project_id)))
    rows.sort(key=lambda r: (_SEV.get(r.severity, 3), r.question_id or r.goal_id or ""))
    findings = [
        {"id": r.id, "kind": r.kind, "severity": r.severity, "question_id": r.question_id, "goal_id": r.goal_id,
         "problem_code": r.problem_code, "problem": r.problem, "quote": r.quote, "suggestion": r.suggestion, "source": r.source}
        for r in rows
    ]
    return {"findings": findings, "cvi": cvi(s, project_id)}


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
