import random
from collections import defaultdict

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.coding.application.commands import current_codebook
from app.modules.coding.infrastructure.models import CodeAssignmentRow, CodingNoteRow, GoldCodingRow, ReliabilityRunRow
from app.modules.ingestion.api import fragments
from app.modules.methods.api import cohen_kappa, landis_koch_band

GOLD_TARGET = 50
GOLD_GOAL = 0.6
MIN_POSITIVE = 10


def codebook(s: Session, project_id: int) -> dict:
    cb = current_codebook(s, project_id)
    if not cb:
        return {}
    counts = code_respondent_counts(s, project_id)
    counted = bool(counts)  # до етапу кодування людей ще ніхто не рахував: це не нуль
    rel = s.scalar(select(ReliabilityRunRow).where(ReliabilityRunRow.project_id == project_id).order_by(ReliabilityRunRow.id.desc()))
    return {
        "version": cb.version, "status": cb.status, "prompt_version": cb.prompt_version,
        "codes": [{**c, "respondents": len(counts.get(c["id"], set())) if counted else None,
                   "reliability": (rel.per_code.get(c["id"]) if rel else None)} for c in cb.codes],
        "reliability": {"alpha": round(rel.alpha, 3), "n_fragments": rel.n_fragments} if rel else None,
    }


def assignments(s: Session, project_id: int, only_verbatim: bool = True) -> list[CodeAssignmentRow]:
    q = select(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id)
    if only_verbatim:
        q = q.where(CodeAssignmentRow.verbatim.is_(True), or_(CodeAssignmentRow.review.is_(None), CodeAssignmentRow.review != "rejected"),
                    or_(CodeAssignmentRow.confidence.is_(None), CodeAssignmentRow.confidence > 0, CodeAssignmentRow.review == "accepted"))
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
        "assignments": [{"id": r.id, "coder": r.coder, "review": r.review or "", "confidence": r.confidence, "fragment": r.fragment_code, "respondent": r.respondent, "code_id": r.code_id, "quote": r.quote,
                         "verbatim": r.verbatim, "stance": r.stance, "verified_source": r.verified_source} for r in rows],
        "notes": [{"fragment": n.fragment_code, "kind": n.kind, "note": n.note} for n in notes],
        "stats": {"total": len(rows), "verbatim": sum(r.verbatim for r in rows),
                  "rejected": sum(not r.verbatim for r in rows)},
    }


def gold(s: Session, project_id: int) -> dict:
    """Золотий набір: людина кодує випадкові фрагменти, не бачачи кодів моделі."""
    frags = sorted(fragments(s, project_id, limit=100000), key=lambda f: f["code"])
    sample = random.Random(project_id * 13 + 5).sample(frags, min(GOLD_TARGET, len(frags)))
    human = {g.fragment_code: set(g.code_ids) for g in s.scalars(select(GoldCodingRow).where(GoldCodingRow.project_id == project_id))}
    model: dict[str, set[str]] = defaultdict(set)
    for a in s.scalars(select(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id, CodeAssignmentRow.coder == "main",
                                                       CodeAssignmentRow.verbatim.is_(True), CodeAssignmentRow.stance == "for")):
        model[a.fragment_code].add(a.code_id)
    done = [f["code"] for f in sample if f["code"] in human]
    per_code = {}
    if len(done) >= 10 and model:
        for code in sorted(set().union(*(human[f] for f in done), *(model[f] for f in done))):
            h, m = [code in human[f] for f in done], [code in model[f] for f in done]
            k = cohen_kappa(h, m)
            rated = sum(h) >= MIN_POSITIVE  # на кількох прикладах каппа нічого не каже
            per_code[code] = {"kappa": round(k, 3) if rated else None, "band": landis_koch_band(k) if rated else "замало прикладів",
                              "human": sum(h), "model": sum(m)}
    rated_kappa = [v["kappa"] for v in per_code.values() if v["kappa"] is not None]
    mean = round(sum(rated_kappa) / len(rated_kappa), 3) if rated_kappa else None
    return {"target": len(sample), "done": len(done), "mean_kappa": mean, "goal": GOLD_GOAL, "per_code": per_code,
            "items": [{"fragment": f["code"], "respondent": f["respondent"], "context": f["context"], "text": f["text"],
                       "code_ids": sorted(human[f["code"]]) if f["code"] in human else None} for f in sample]}


def new_code_notes(s: Session, project_id: int) -> list[tuple[str, str]]:
    rows = s.scalars(select(CodingNoteRow).where(CodingNoteRow.project_id == project_id, CodingNoteRow.kind == "new_code"))
    return [(n.fragment_code, n.note.split(":")[0].strip()) for n in rows]
