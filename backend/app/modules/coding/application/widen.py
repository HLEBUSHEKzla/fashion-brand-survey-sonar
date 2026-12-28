"""Думки поза кодбуком.

Кодувальник читає людей окремо і записує нову думку щоразу іншими словами. Поодинці такі записи
нічого не важать, хоча разом за ними може стояти десяток людей. Тут їх зводять у коди, а потім
за новими кодами переглядають увесь корпус.
"""
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.coding.application.commands import _batches, codebook_xml, current_codebook
from app.modules.coding.infrastructure.models import CodeAssignmentRow, CodebookRow, CodingNoteRow
from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import documents_block, get_gateway
from app.modules.methods.api import is_verbatim
from app.shared.prompts import load_prompt

MIN_PEOPLE = 3  # менше людей — думка лишається поодиноким записом
MAX_NEW = 8


class FoundCode(BaseModel):
    name: str
    definition: str
    include: str
    exclude: str
    note_ids: list[int]


class MergeOut(BaseModel):
    codes: list[FoundCode]


class Hit(BaseModel):
    fragment_id: str
    code_id: str
    quote: str
    stance: str = Field(default="for", description="for | against")
    prompted: bool = Field(default=False, description="лише згода з підказкою в самому питанні")


class CollectOut(BaseModel):
    hits: list[Hit]


def recurring(codes: list[FoundCode], people: dict[int, str]) -> list[FoundCode]:
    """Лишає коди, за якими стоїть досить різних людей. Кількість рахує код, а не модель."""
    ok = [c for c in codes if len({people[i] for i in c.note_ids if i in people}) >= MIN_PEOPLE]
    return sorted(ok, key=lambda c: -len({people[i] for i in c.note_ids if i in people}))[:MAX_NEW]


def widen_codebook(s: Session, project_id: int, run_id: int | None = None) -> dict:
    cb = current_codebook(s, project_id)
    frags = fragments(s, project_id, limit=100000)
    by_code = {f["code"]: f for f in frags}
    notes = [n for n in s.scalars(select(CodingNoteRow).where(CodingNoteRow.project_id == project_id, CodingNoteRow.kind == "new_code"))
             if n.fragment_code in by_code]
    people = {i: by_code[n.fragment_code]["respondent"] for i, n in enumerate(notes)}
    if not cb or len(set(people.values())) < MIN_PEOPLE:
        return {"new_codes": 0, "assignments": 0}

    system, _ = load_prompt("coding", "merge")
    lines = "\n".join(f"{i}. [{people[i]}] {n.note}" for i, n in enumerate(notes))
    user = f"{codebook_xml(cb)}\n<records>\n{lines}\n</records>\nЗнайди повторювані думки серед записів і поверни коди за схемою."
    merged = get_gateway().run(task="coding.merge", system=system, user=user, schema=MergeOut, effort="medium",
                               max_tokens=12000, project_id=project_id, run_id=run_id).parsed
    found = recurring(merged.codes, people)
    if not found:
        return {"new_codes": 0, "assignments": 0}

    taken = {c["id"] for c in cb.codes}
    ids = [f"NEW_{i}" for i in range(1, 100) if f"NEW_{i}" not in taken][:len(found)]
    new = [{"id": cid, "name": c.name, "definition": c.definition, "include": c.include, "exclude": c.exclude, "example": "",
            "example_source": "", "origin": "found"} for cid, c in zip(ids, found)]
    hits = _collect(project_id, run_id, new, frags)

    total, seen = 0, set()
    for h in hits:
        f = by_code.get(h.fragment_id)
        stance = "against" if h.stance == "against" else "for"
        if not f or h.code_id not in ids or (h.fragment_id, h.code_id, stance) in seen or not is_verbatim(h.quote, f["text"], case_sensitive=False):
            continue
        seen.add((h.fragment_id, h.code_id, stance))
        code = new[ids.index(h.code_id)]
        if stance == "for" and not code["example"]:
            code.update(example=h.quote, example_source=f["code"])
        s.add(CodeAssignmentRow(
            project_id=project_id, fragment_id=f["id"], fragment_code=f["code"], respondent=f["respondent"], source_type=f["source_type"],
            code_id=h.code_id, quote=h.quote, verbatim=True, stance=stance, prompted=h.prompted,
            verified_source=f["source_type"] != "transcript" or bool(f.get("transcript_verified"))))
        total += 1
    for c in found:
        for i in c.note_ids:
            if i in people:
                notes[i].kind = "merged_code"
    s.add(CodebookRow(project_id=project_id, version=cb.version + 1, status="approved", codes=[*cb.codes, *new], prompt_version=cb.prompt_version))
    s.commit()
    return {"new_codes": len(new), "assignments": total}


def _collect(project_id: int, run_id: int | None, codes: list[dict], frags: list[dict]) -> list[Hit]:
    system, _ = load_prompt("coding", "collect")
    book = codebook_xml(CodebookRow(project_id=project_id, version=0, codes=codes))
    small = _batches(frags)
    parts = [[f for b in small[i::5] for f in b] for i in range(5)]

    def one(part: list[dict]) -> list[Hit]:
        user = documents_block(corpus_documents(part)) + "\nЗнайди всі місця, де застосовні ці коди, і поверни їх за схемою."
        return get_gateway().run(task="coding.collect", system=system, user=user, schema=CollectOut, effort="low", max_tokens=16000,
                                 cached_context=book, project_id=project_id, run_id=run_id).parsed.hits

    with ThreadPoolExecutor(max_workers=5) as pool:
        return [h for out in pool.map(one, [p for p in parts if p]) for h in out]
