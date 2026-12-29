"""Кодбук, кодування, перевірка цитат і надійність (А2–А4 з ТЗ)."""
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.projects.api import get_context
from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import ModelRole, documents_block, get_gateway
from app.modules.methods.api import cohen_kappa, is_verbatim, krippendorff_alpha_nominal, landis_koch_band, needs_recode
from app.modules.coding.infrastructure.models import CodeAssignmentRow, CodebookRow, CodingNoteRow, GoldCodingRow, ReliabilityRunRow
from app.shared.db import SessionLocal
from app.shared.events import subscribe
from app.shared.prompts import load_prompt

CODEBOOK_SAMPLE_CHARS = 60_000


# ---------- схеми відповідей моделі ----------

class CodeDef(BaseModel):
    id: str = Field(description="короткий латинський ідентифікатор, напр. PAIN_SLIDING")
    name: str
    definition: str
    include: str = Field(description="коли застосовувати")
    exclude: str = Field(description="коли не застосовувати")
    example: str = Field(description="дослівна цитата з даних")


class CodebookOut(BaseModel):
    codes: list[CodeDef]
    notes: str | None = None
    insufficient_evidence: str | None = None


class Assignment(BaseModel):
    code_id: str
    quote: str
    stance: str = Field(default="for", description="for | against")
    prompted: bool = Field(default=False, description="лише згода з підказкою в самому питанні")


class FragmentCoding(BaseModel):
    fragment_id: str
    assignments: list[Assignment]


class NewCode(BaseModel):
    name: str
    definition: str
    fragment_id: str


class Ambiguous(BaseModel):
    fragment_id: str
    reason: str


class CodingOut(BaseModel):
    fragments: list[FragmentCoding]
    new_codes: list[NewCode] = []
    ambiguous: list[Ambiguous] = []


# ---------- кодбук ----------

def current_codebook(s: Session, project_id: int) -> CodebookRow | None:
    return s.scalar(select(CodebookRow).where(CodebookRow.project_id == project_id).order_by(CodebookRow.version.desc()))


def link_examples(codes: list[dict], frags: list[dict]) -> list[dict]:
    """Приклад у кодбуку теж має бути зі слів людей: дослівний отримує посилання на фрагмент, переказ прибирається."""
    said = [f for f in frags if f.get("speaker_role") != "interviewer"]
    out = []
    for c in codes:
        src = next((f["code"] for f in said if c.get("example") and is_verbatim(c["example"], f["text"], case_sensitive=False)), "")
        out.append({**c, "example": c["example"] if src else "", "example_source": src})
    return out


def build_codebook(s: Session, project_id: int, run_id: int | None = None) -> CodebookRow:
    frags = fragments(s, project_id, limit=100000)
    if not frags:
        raise ValueError("Немає фрагментів: спершу імпортуйте дані")
    rnd = random.Random(project_id)
    rnd.shuffle(frags)
    sample, size = [], 0
    for f in frags:
        if size > CODEBOOK_SAMPLE_CHARS:
            break
        sample.append(f)
        size += len(f["text"])
    system, version = load_prompt("coding", "codebook", goods=get_context(s, project_id).goods)
    user = (documents_block(corpus_documents(sample))
            + "\nСклади кодбук на 12–22 коди за цими фрагментами і поверни його за схемою.")
    res = get_gateway().run(task="coding.codebook", system=system, user=user, schema=CodebookOut,
                            effort="medium", max_tokens=16000, project_id=project_id, run_id=run_id)
    prev = current_codebook(s, project_id)
    row = CodebookRow(project_id=project_id, version=(prev.version + 1) if prev else 1, status="draft",
                      codes=link_examples([{**c.model_dump(), "origin": "model"} for c in res.parsed.codes], frags), prompt_version=version)
    s.add(row)
    s.commit()
    return row


def approve_codebook(s: Session, project_id: int) -> None:
    cb = current_codebook(s, project_id)
    if cb:
        frags = fragments(s, project_id, limit=100000)
        cb.codes = [c if c.get("origin") == "human" else link_examples([c], frags)[0] for c in cb.codes]
        cb.status = "approved"
        s.commit()


def edit_code(s: Session, project_id: int, code_id: str, patch: dict) -> dict:
    cb = current_codebook(s, project_id)
    codes = [dict(c) for c in cb.codes]
    for c in codes:
        if c["id"] == code_id:
            c.update({k: v for k, v in patch.items() if k in ("name", "definition", "include", "exclude", "example")})
            c["origin"] = "human"
            cb.codes = codes
            s.commit()
            return c
    raise KeyError(code_id)


def codebook_xml(cb: CodebookRow) -> str:
    lines = [f'<codebook version="{cb.version}">']
    for c in cb.codes:
        lines.append(f'<code id="{c["id"]}" name="{c["name"]}">\nВизначення: {c["definition"]}\n'
                     f'Застосовувати: {c["include"]}\nНе застосовувати: {c["exclude"]}\nПриклад: {c["example"]}\n</code>')
    lines.append("</codebook>")
    return "\n".join(lines)


# ---------- кодування ----------

def _code_batch(goods: str, project_id: int, run_id: int | None, cb_xml: str, valid: set[str], batch: list[dict],
                role: ModelRole = ModelRole.MAIN, task: str = "coding.code") -> CodingOut:
    system, _ = load_prompt("coding", "coder", goods=goods)
    user = documents_block(corpus_documents(batch)) + "\nЗакодуй кожен фрагмент за кодбуком і поверни результат за схемою."
    res = get_gateway().run(task=task, system=system, user=user, schema=CodingOut, role=role, effort="low",
                            max_tokens=16000, cached_context=cb_xml, project_id=project_id, run_id=run_id)
    return res.parsed


def _batches(frags: list[dict]) -> list[list[dict]]:
    """Інтерв'ю та розшифровки — по респонденту, форми — пачками по 6 респондентів."""
    by_resp: dict[str, list[dict]] = defaultdict(list)
    for f in frags:
        by_resp[f["respondent"]].append(f)
    batches, forms = [], []
    for resp, items in by_resp.items():
        if items[0]["source_type"] == "form":
            forms.append(items)
        else:
            batches.append(items)
    for i in range(0, len(forms), 6):
        batches.append([f for group in forms[i:i + 6] for f in group])
    return batches


def code_all(s: Session, project_id: int, run_id: int | None = None, workers: int = 8) -> dict:
    cb = current_codebook(s, project_id)
    if not cb or cb.status != "approved":
        raise ValueError("Кодбук ще не затверджено людиною")
    frags = fragments(s, project_id, limit=100000)
    by_code = {f["code"]: f for f in frags}
    valid = {c["id"] for c in cb.codes}
    cb_xml = codebook_xml(cb)
    goods = get_context(s, project_id).goods

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda b: _code_batch(goods, project_id, run_id, cb_xml, valid, b), _batches(frags)))

    # ручні кодування людини переживають повторний прогін моделі
    s.execute(delete(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id, CodeAssignmentRow.coder != "human"))
    s.execute(delete(CodingNoteRow).where(CodingNoteRow.project_id == project_id))
    stats = {"assignments": 0, "rejected_quotes": 0, "new_codes": 0, "ambiguous": 0}
    for out in results:
        for fc in out.fragments:
            f = by_code.get(fc.fragment_id)
            if not f:
                continue
            for a in fc.assignments:
                if a.code_id not in valid:
                    continue
                ok = is_verbatim(a.quote, f["text"], case_sensitive=False)
                if not ok:
                    stats["rejected_quotes"] += 1
                    s.add(CodingNoteRow(project_id=project_id, fragment_code=f["code"], kind="rejected_quote",
                                        note=f"{a.code_id}: цитати «{a.quote[:200]}» немає у фрагменті"))
                s.add(CodeAssignmentRow(
                    project_id=project_id, fragment_id=f["id"], fragment_code=f["code"], respondent=f["respondent"],
                    source_type=f["source_type"], code_id=a.code_id, quote=a.quote, verbatim=ok,
                    verified_source=f["source_type"] != "transcript" or bool(f.get("transcript_verified")),
                    stance="against" if a.stance == "against" else "for", prompted=a.prompted,
                ))
                stats["assignments"] += ok
        for n in out.new_codes:
            stats["new_codes"] += 1
            s.add(CodingNoteRow(project_id=project_id, fragment_code=n.fragment_id, kind="new_code",
                                note=f"{n.name}: {n.definition}"))
        for a in out.ambiguous:
            stats["ambiguous"] += 1
            s.add(CodingNoteRow(project_id=project_id, fragment_code=a.fragment_id, kind="ambiguous", note=a.reason))
    s.commit()
    return stats


# ---------- надійність (А4) ----------

def reliability(s: Session, project_id: int, run_id: int | None = None, workers: int = 8) -> dict:
    """Другий кодувальник (інша модель) незалежно кодує всі фрагменти.

    Згода рахується по кожному коду. Код, який поставили обидва, має впевненість 1, лише перший — 0,5.
    Знайдене тільки другим кодувальником іде людині на перегляд, у докази саме не потрапляє.
    """
    cb = current_codebook(s, project_id)
    frags = fragments(s, project_id, limit=100000)
    by_code = {f["code"]: f for f in frags}
    valid = {c["id"] for c in cb.codes}
    cb_xml = codebook_xml(cb)
    goods = get_context(s, project_id).goods
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outs = list(pool.map(lambda b: _code_batch(goods, project_id, run_id, cb_xml, valid, b, role=ModelRole.SKEPTIC,
                                                   task="coding.reliability"), _batches(frags)))
    second: dict[str, set[tuple[str, str]]] = defaultdict(set)
    quotes: dict[tuple[str, str, str], str] = {}
    for out in outs:
        for fc in out.fragments:
            f = by_code.get(fc.fragment_id)
            for a in fc.assignments if f else []:
                stance = "against" if a.stance == "against" else "for"
                if a.code_id in valid and is_verbatim(a.quote, f["text"], case_sensitive=False):
                    second[fc.fragment_id].add((a.code_id, stance))
                    quotes[(fc.fragment_id, a.code_id, stance)] = a.quote
    first: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for r in s.scalars(select(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id,
                                                       CodeAssignmentRow.verbatim.is_(True),
                                                       CodeAssignmentRow.coder == "main")):
        first[r.fragment_code].add((r.code_id, r.stance))
        r.confidence = 1.0 if (r.code_id, r.stance) in second[r.fragment_code] else 0.5
    s.execute(delete(CodingNoteRow).where(CodingNoteRow.project_id == project_id, CodingNoteRow.kind.in_(("second_coder", "self_check"))))
    for (frag, code, stance), quote in quotes.items():
        if (code, stance) not in first[frag]:
            mark = " (проти)" if stance == "against" else ""
            s.add(CodingNoteRow(project_id=project_id, fragment_code=frag, kind="second_coder", note=f"{code}{mark}: «{quote[:200]}»"))

    per_code, units = {}, []
    for code in sorted(valid):
        a = [(code, "for") in first[f] for f in by_code]
        b = [(code, "for") in second[f] for f in by_code]
        if not any(a) and not any(b):
            continue
        k = cohen_kappa(a, b)
        per_code[code] = {"kappa": round(k, 3), "band": landis_koch_band(k), "recode": needs_recode(k),
                          "main": sum(a), "second": sum(b)}
        units.extend([[x, y] for x, y in zip(a, b)])
    alpha = krippendorff_alpha_nominal(units) if units else 0.0
    s.add(ReliabilityRunRow(project_id=project_id, n_fragments=len(frags), alpha=alpha, per_code=per_code))
    s.commit()
    checked = self_check(s, project_id, run_id)
    return {**checked, "alpha": alpha, "n_fragments": len(frags), "weak_codes": [c for c, v in per_code.items() if v["recode"]]}


class SelfCheck(BaseModel):
    index: int
    keep: bool
    reason: str


class SelfCheckOut(BaseModel):
    checks: list[SelfCheck]


def self_check(s: Session, project_id: int, run_id: int | None = None) -> dict:
    """Спірні коди (поставив лише один кодувальник) звіряються з визначенням. Відхилені видно людині, у докази не йдуть."""
    cb = current_codebook(s, project_id)
    text = {f["code"]: f for f in fragments(s, project_id, limit=100000)}
    rows = [r for r in s.scalars(select(CodeAssignmentRow).where(
        CodeAssignmentRow.project_id == project_id, CodeAssignmentRow.coder == "main", CodeAssignmentRow.verbatim.is_(True),
        CodeAssignmentRow.confidence == 0.5)) if r.fragment_code in text]
    system, _ = load_prompt("coding", "selfcheck")
    dropped = 0
    for start in range(0, len(rows), 40):
        batch = rows[start:start + 40]
        items = [{"index": i, "code": r.code_id, "stance": r.stance, "quote": r.quote, "question": text[r.fragment_code]["context"][:300],
                  "fragment": text[r.fragment_code]["text"]} for i, r in enumerate(batch)]
        res = get_gateway().run(task="coding.selfcheck", system=system, schema=SelfCheckOut, effort="low", max_tokens=12000,
                                user=f"<items>\n{json.dumps(items, ensure_ascii=False, indent=1)}\n</items>\nПеревір кожен випадок за кодбуком.",
                                cached_context=codebook_xml(cb), project_id=project_id, run_id=run_id)
        for c in res.parsed.checks:
            if 0 <= c.index < len(batch) and not c.keep:
                r = batch[c.index]
                r.confidence = 0.0
                dropped += 1
                s.add(CodingNoteRow(project_id=project_id, fragment_code=r.fragment_code, kind="self_check", note=f"{r.code_id}: {c.reason}"))
    s.commit()
    return {"disputed": len(rows), "dropped": dropped}


# ---------- ручні правки ----------

def add_code(s: Session, project_id: int, data: dict) -> dict:
    cb = current_codebook(s, project_id)
    if not cb:
        cb = CodebookRow(project_id=project_id, version=1, status="draft", codes=[], prompt_version="human")
        s.add(cb)
    n = 1 + max((int(c["id"][2:]) for c in cb.codes if c["id"].startswith("H_") and c["id"][2:].isdigit()), default=0)
    code = {"id": f"H_{n}", **{k: data.get(k, "") for k in ("name", "definition", "include", "exclude", "example")}, "origin": "human"}
    cb.codes = [*cb.codes, code]
    s.commit()
    return code


def delete_code(s: Session, project_id: int, code_id: str) -> None:
    cb = current_codebook(s, project_id)
    if not cb or code_id not in {c["id"] for c in cb.codes}:
        raise KeyError(code_id)
    cb.codes = [c for c in cb.codes if c["id"] != code_id]
    s.execute(delete(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id, CodeAssignmentRow.code_id == code_id))
    s.commit()


def add_coding(s: Session, project_id: int, fragment: str, code_id: str, quote: str, stance: str) -> int:
    f = next((x for x in fragments(s, project_id, limit=100000) if x["code"] == fragment), None)
    cb = current_codebook(s, project_id)
    if not f or not cb or code_id not in {c["id"] for c in cb.codes}:
        raise KeyError(fragment)
    if not is_verbatim(quote, f["text"], case_sensitive=False):
        raise ValueError("Цитата має дослівно бути у фрагменті")
    row = CodeAssignmentRow(project_id=project_id, fragment_id=f["id"], fragment_code=fragment, respondent=f["respondent"],
                            source_type=f["source_type"], code_id=code_id, quote=quote.strip(), verbatim=True,
                            verified_source=f["source_type"] != "transcript" or bool(f.get("transcript_verified")),
                            stance="against" if stance == "against" else "for", coder="human", review="accepted")
    s.add(row)
    s.commit()
    return row.id


def review_coding(s: Session, project_id: int, coding_id: int, review: str) -> None:
    row = s.get(CodeAssignmentRow, coding_id)
    if row is None or row.project_id != project_id:
        raise KeyError(coding_id)
    if review not in ("", "accepted", "rejected"):
        raise ValueError("review: accepted, rejected або порожньо")
    row.review = review
    s.commit()


def save_gold(s: Session, project_id: int, fragment: str, code_ids: list[str], user_name: str) -> None:
    cb = current_codebook(s, project_id)
    valid = {c["id"] for c in cb.codes} if cb else set()
    if not set(code_ids) <= valid:
        raise ValueError("Невідомий код")
    s.execute(delete(GoldCodingRow).where(GoldCodingRow.project_id == project_id, GoldCodingRow.fragment_code == fragment))
    s.add(GoldCodingRow(project_id=project_id, fragment_code=fragment, code_ids=code_ids, user_name=user_name))
    s.commit()


# ---------- реакція на зміни даних ----------

def _on_fragment_changed(p: dict) -> None:
    """Після правки тексту цитата, якої в ньому більше немає, перестає бути доказом."""
    with SessionLocal() as s:
        f = next((x for x in fragments(s, p["project_id"], limit=100000) if x["id"] == p["fragment_id"]), None)
        for r in s.scalars(select(CodeAssignmentRow).where(CodeAssignmentRow.fragment_id == p["fragment_id"])):
            r.verbatim = bool(f) and is_verbatim(r.quote, f["text"], case_sensitive=False)
        s.commit()


def _on_respondent_deleted(p: dict) -> None:
    with SessionLocal() as s:
        s.execute(delete(CodeAssignmentRow).where(CodeAssignmentRow.project_id == p["project_id"],
                                                  CodeAssignmentRow.respondent == p["code"]))
        s.commit()


subscribe("FragmentChanged", _on_fragment_changed)
subscribe("RespondentDeleted", _on_respondent_deleted)
