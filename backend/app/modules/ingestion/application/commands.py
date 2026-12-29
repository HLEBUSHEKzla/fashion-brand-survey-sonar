"""Сценарії прийому даних. Конвеєр обробки фрагмента (Chain of Responsibility):
парсинг → ролі дикторів → знеособлення → нарізка на фрагменти → подія FragmentsCreated.
"""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.ingestion.domain.anonymizer import Anonymizer
from app.modules.ingestion.domain.entities import INTERVIEWER, RESPONDENT, ParsedSource
from app.modules.ingestion.domain.parsers import guess_roles, parser_for
from app.modules.ingestion.infrastructure.models import FragmentRow, ImportRow, RespondentRow
from app.shared.events import publish

ROLES = (INTERVIEWER, RESPONDENT)
AUDIENCES = ("", "own", "strangers")


def import_file(s: Session, project_id: int, filename: str, data: bytes, plan_questions: dict[str, dict], audience: str = "") -> dict:
    """audience — хто ці люди для бренду, якщо в самому файлі про це не сказано."""
    if audience not in AUDIENCES:
        raise ValueError("Люди з файлу або знають вас, або ні")
    sources = parser_for(filename).parse(filename, data, plan_questions)
    stats = {"file": filename, "respondents": 0, "fragments": 0, "replacements": 0, "minors_skipped": 0}
    for src in sources:
        if src.minor:
            stats["minors_skipped"] += 1
            continue
        src.audience = src.audience or audience
        stats["fragments"] += _store(s, project_id, filename, src, stats)
        stats["respondents"] += 1
    s.execute(delete(ImportRow).where(ImportRow.project_id == project_id, ImportRow.file == filename))
    s.add(ImportRow(project_id=project_id, file=filename, people=stats["respondents"], minors=stats["minors_skipped"]))
    s.commit()
    publish(s, "FragmentsCreated", {"project_id": project_id, "file": filename, **stats})
    return stats


def _store(s: Session, project_id: int, filename: str, src: ParsedSource, stats: dict) -> int:
    # повторний імпорт того самого респондента замінює його дані
    old = s.scalar(select(RespondentRow).where(RespondentRow.project_id == project_id, RespondentRow.code == src.respondent_code))
    if old:
        s.execute(delete(FragmentRow).where(FragmentRow.respondent_id == old.id))
        s.delete(old)
        s.commit()

    roles = guess_roles(src.turns) if src.source_type != "form" else {}
    anon = Anonymizer(src.known_names, src.known_contacts)
    resp = RespondentRow(
        project_id=project_id, code=src.respondent_code, source_type=src.source_type, source_file=filename,
        service=src.service, speaker_roles=roles, answers={k: anon(v) for k, v in src.answers.items()},
        audience=src.audience, seconds=src.seconds, versions=src.versions,
    )
    s.add(resp)
    s.flush()

    n, last_question = 0, ""
    for i, t in enumerate(src.turns):
        role = RESPONDENT if src.source_type == "form" else roles.get(t.speaker_label, RESPONDENT)
        text = anon(t.text)
        if role == INTERVIEWER:
            last_question = text
        suffix = t.question_id if t.question_id else f"{i + 1:03d}"
        s.add(FragmentRow(
            project_id=project_id, respondent_id=resp.id, code=f"{src.respondent_code}-{suffix}",
            source_type=src.source_type, question_id=t.question_id, speaker_label=t.speaker_label,
            speaker_role=role, context=last_question if role == RESPONDENT else "", text=text,
            start=t.start, end=t.end, low_confidence=[anon(x) for x in t.low_confidence], order=i,
        ))
        n += role == RESPONDENT
    s.commit()
    stats["replacements"] += anon.replaced
    return n


def update_respondent(s: Session, project_id: int, respondent_id: int, transcript_verified: bool | None,
                      speaker_roles: dict[str, str] | None, audience: str | None = None) -> RespondentRow:
    r = s.get(RespondentRow, respondent_id)
    if r is None or r.project_id != project_id:
        raise KeyError(respondent_id)
    if transcript_verified is not None:
        r.transcript_verified = transcript_verified
    if speaker_roles:
        r.speaker_roles = {**r.speaker_roles, **speaker_roles}
        for f in s.scalars(select(FragmentRow).where(FragmentRow.respondent_id == r.id)):
            f.speaker_role = r.speaker_roles.get(f.speaker_label, f.speaker_role)
    if audience is not None:
        if audience not in AUDIENCES:
            raise ValueError("Людина або знає вас, або ні")
        r.audience = audience
    s.commit()
    if audience is not None:
        publish(s, "AudienceChanged", {"project_id": project_id})
    return r


def set_audience(s: Session, project_id: int, codes: list[str], audience: str) -> int:
    """Позначити кількох людей одразу, наприклад увесь файл із реклами. «Не знаємо» — теж відповідь."""
    audience = "" if audience == "unknown" else audience
    if audience not in AUDIENCES:
        raise ValueError("Люди або знають вас, або ні")
    rows = list(s.scalars(select(RespondentRow).where(RespondentRow.project_id == project_id, RespondentRow.code.in_(codes))))
    for r in rows:
        r.audience = audience
    s.commit()
    publish(s, "AudienceChanged", {"project_id": project_id})
    return len(rows)


def edit_fragment(s: Session, project_id: int, fragment_id: int, text: str | None, speaker_role: str | None) -> None:
    """Ручне виправлення знеособлення або ролі. Правила знеособлення застосовуються і до нового тексту."""
    f = s.get(FragmentRow, fragment_id)
    if f is None or f.project_id != project_id:
        raise KeyError(fragment_id)
    if text is not None:
        if not text.strip():
            raise ValueError("Текст фрагмента не може бути порожнім")
        f.text = Anonymizer()(text.strip())
    if speaker_role is not None:
        if speaker_role not in ROLES:
            raise ValueError("Роль може бути interviewer або respondent")
        f.speaker_role = speaker_role
    s.commit()
    publish(s, "FragmentChanged", {"project_id": project_id, "code": f.code, "fragment_id": f.id,
                                   "is_respondent": f.speaker_role == RESPONDENT})


def delete_respondent(s: Session, project_id: int, respondent_id: int) -> None:
    r = s.get(RespondentRow, respondent_id)
    if r is None or r.project_id != project_id:
        raise KeyError(respondent_id)
    code = r.code
    s.execute(delete(FragmentRow).where(FragmentRow.respondent_id == r.id))
    s.delete(r)
    s.commit()
    publish(s, "RespondentDeleted", {"project_id": project_id, "code": code})
