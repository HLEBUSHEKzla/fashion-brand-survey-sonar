from statistics import median

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.ingestion.domain.quality import find_duplicates, respondent_flags, sample_warnings
from app.modules.ingestion.infrastructure.models import FragmentRow, ImportRow, RespondentRow

from app.shared.events import answer


def respondents(s: Session, project_id: int) -> list[dict]:
    counts = dict(s.execute(
        select(FragmentRow.respondent_id, func.count())
        .where(FragmentRow.project_id == project_id, FragmentRow.speaker_role == "respondent")
        .group_by(FragmentRow.respondent_id)
    ).all())
    rows = s.scalars(select(RespondentRow).where(RespondentRow.project_id == project_id).order_by(RespondentRow.code))
    return [
        {"id": r.id, "code": r.code, "source_type": r.source_type, "source_file": r.source_file, "service": r.service,
         "speaker_roles": r.speaker_roles, "transcript_verified": r.transcript_verified, "answers": r.answers,
         "audience": r.audience or "", "seconds": r.seconds, "versions": r.versions or {}, "came": r.created_at, "fragments": counts.get(r.id, 0)}
        for r in rows
    ]


def fragments(s: Session, project_id: int, q: str | None = None, source_type: str | None = None,
              respondent: str | None = None, only_respondent: bool = True, limit: int = 2000) -> list[dict]:
    stmt = select(FragmentRow, RespondentRow).join(RespondentRow, FragmentRow.respondent_id == RespondentRow.id)
    stmt = stmt.where(FragmentRow.project_id == project_id)
    if only_respondent:
        stmt = stmt.where(FragmentRow.speaker_role == "respondent")
    if source_type:
        stmt = stmt.where(FragmentRow.source_type == source_type)
    if respondent:
        stmt = stmt.where(RespondentRow.code == respondent)
    if q:
        # повнотекстовий пошук: усі слова запиту, без урахування регістру
        for word in q.split():
            stmt = stmt.where(or_(FragmentRow.text.ilike(f"%{word}%"), FragmentRow.context.ilike(f"%{word}%")))
    stmt = stmt.order_by(RespondentRow.code, FragmentRow.order).limit(limit)
    return [_frag(f, r) for f, r in s.execute(stmt)]


def _frag(f: FragmentRow, r: RespondentRow) -> dict:
    return {
        "id": f.id, "code": f.code, "respondent": r.code, "respondent_id": r.id, "source_type": f.source_type,
        "question_id": f.question_id, "speaker_label": f.speaker_label, "speaker_role": f.speaker_role,
        "context": f.context, "text": f.text, "start": f.start, "end": f.end, "low_confidence": f.low_confidence,
        "transcript_verified": r.transcript_verified if r.source_type == "transcript" else None,
    }


def fragment_index(s: Session, project_id: int) -> dict[int, dict]:
    return {f["id"]: f for f in fragments(s, project_id, limit=100000)}


def duplicates(s: Session, project_id: int) -> dict[str, str]:
    texts: dict[str, list[str]] = {}
    for f in fragments(s, project_id, limit=100000):
        texts.setdefault(f["respondent"], []).append(f["text"])
    return find_duplicates({k: " ".join(v) for k, v in texts.items()})


def groups(s: Session, project_id: int) -> dict:
    """Кого вже почули: своїх, незнайомих і тих, про кого не знаємо. Копії анкет людей не додають."""
    copies = duplicates(s, project_id)
    people = [r for r in respondents(s, project_id) if r["code"] not in copies]
    count = lambda kind: sum(r["audience"] == kind for r in people)  # noqa: E731
    files = list(s.scalars(select(ImportRow).where(ImportRow.project_id == project_id)))
    minors, adults = sum(f.minors for f in files), sum(f.people for f in files)
    return {"people": len(people), "own": count("own"), "strangers": count("strangers"), "unknown": count(""),
            "talks": sum(r["source_type"] != "form" for r in people), "minors": minors, "minors_share": minors / (minors + adults) if minors else 0.0}


def _facts(s: Session, payload: dict) -> dict:
    g = groups(s, payload["project_id"])
    return {"people": g["people"], "strangers": g["strangers"], "people_unmarked": g["unknown"], "minors_share": g["minors_share"]}


answer("JourneyFacts", _facts)


def data_quality(s: Session, project_id: int, questions: dict[str, dict]) -> dict:
    texts: dict[str, list[str]] = {}
    for f in fragments(s, project_id, limit=100000):
        texts.setdefault(f["respondent"], []).append(f["text"])
    dup = duplicates(s, project_id)
    out, by_source = [], {}
    everyone = respondents(s, project_id)
    times = [r["seconds"] for r in everyone if r["seconds"]]
    usual = median(times) if times else None
    for r in everyone:
        by_source[r["source_type"]] = by_source.get(r["source_type"], 0) + 1
        flags = respondent_flags(texts.get(r["code"], []), r["answers"], questions, r["seconds"], usual) if r["source_type"] == "form" else []
        if r["code"] in dup:
            flags.insert(0, {"kind": "duplicate", "duplicate_of": dup[r["code"]],
                             "note": f"Відповіді майже повністю збігаються з {dup[r['code']]}. У доказах вони рахуються як одна людина."})
        if flags:
            out.append({"code": r["code"], "flags": flags})
    return {"respondents": out, "sample": {"n": sum(by_source.values()), "by_source": by_source,
                                           "warnings": sample_warnings(by_source)}}
