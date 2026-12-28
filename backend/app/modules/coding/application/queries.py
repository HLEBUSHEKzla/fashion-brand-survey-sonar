from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.coding.application.commands import current_codebook
from app.modules.coding.infrastructure.models import CodeAssignmentRow, CodingNoteRow, ReliabilityRunRow


def codebook(s: Session, project_id: int) -> dict:
    cb = current_codebook(s, project_id)
    if not cb:
        return {}
    counts = code_respondent_counts(s, project_id)
    rel = s.scalar(select(ReliabilityRunRow).where(ReliabilityRunRow.project_id == project_id).order_by(ReliabilityRunRow.id.desc()))
    return {
        "version": cb.version, "status": cb.status, "prompt_version": cb.prompt_version,
        "codes": [{**c, "respondents": len(counts.get(c["id"], set())),
                   "reliability": (rel.per_code.get(c["id"]) if rel else None)} for c in cb.codes],
        "reliability": {"alpha": round(rel.alpha, 3), "n_fragments": rel.n_fragments} if rel else None,
    }


def assignments(s: Session, project_id: int, only_verbatim: bool = True) -> list[CodeAssignmentRow]:
    q = select(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id)
    if only_verbatim:
        q = q.where(CodeAssignmentRow.verbatim.is_(True))
    return list(s.scalars(q))


def code_respondent_counts(s: Session, project_id: int) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for a in assignments(s, project_id):
        if a.stance == "for":
            out[a.code_id].add(a.respondent)
    return out


def codings(s: Session, project_id: int) -> dict:
    rows = assignments(s, project_id, only_verbatim=False)
    notes = list(s.scalars(select(CodingNoteRow).where(CodingNoteRow.project_id == project_id)))
    return {
        "assignments": [{"fragment": r.fragment_code, "respondent": r.respondent, "code_id": r.code_id, "quote": r.quote,
                         "verbatim": r.verbatim, "stance": r.stance, "verified_source": r.verified_source} for r in rows],
        "notes": [{"fragment": n.fragment_code, "kind": n.kind, "note": n.note} for n in notes],
        "stats": {"total": len(rows), "verbatim": sum(r.verbatim for r in rows),
                  "rejected": sum(not r.verbatim for r in rows)},
    }
