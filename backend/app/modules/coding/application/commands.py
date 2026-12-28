"""Кодбук, кодування, перевірка цитат і надійність (А2–А4 з ТЗ)."""
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import ModelRole, documents_block, get_gateway
from app.modules.methods.api import cohen_kappa, is_verbatim, krippendorff_alpha_nominal, landis_koch_band, needs_recode
from app.modules.coding.infrastructure.models import CodeAssignmentRow, CodebookRow, CodingNoteRow, ReliabilityRunRow
from app.shared.db import SessionLocal
from app.shared.prompts import load_prompt

CODEBOOK_SAMPLE_CHARS = 60_000
RELIABILITY_SAMPLE = 30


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
    system, version = load_prompt("coding", "codebook")
    user = (documents_block(corpus_documents(sample))
            + "\nСклади кодбук на 12–22 коди за цими фрагментами і поверни його за схемою.")
    res = get_gateway().run(task="coding.codebook", system=system, user=user, schema=CodebookOut,
                            effort="medium", max_tokens=16000, project_id=project_id, run_id=run_id)
    prev = current_codebook(s, project_id)
    row = CodebookRow(project_id=project_id, version=(prev.version + 1) if prev else 1, status="draft",
                      codes=[{**c.model_dump(), "origin": "model"} for c in res.parsed.codes], prompt_version=version)
    s.add(row)
    s.commit()
    return row


def approve_codebook(s: Session, project_id: int) -> None:
    cb = current_codebook(s, project_id)
    if cb:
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

def _code_batch(project_id: int, run_id: int | None, cb_xml: str, valid: set[str], batch: list[dict],
                role: ModelRole = ModelRole.MAIN, task: str = "coding.code") -> CodingOut:
    system, _ = load_prompt("coding", "coder")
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


def code_all(s: Session, project_id: int, run_id: int | None = None, workers: int = 4) -> dict:
    cb = current_codebook(s, project_id)
    if not cb or cb.status != "approved":
        raise ValueError("Кодбук ще не затверджено людиною")
    frags = fragments(s, project_id, limit=100000)
    by_code = {f["code"]: f for f in frags}
    valid = {c["id"] for c in cb.codes}
    cb_xml = codebook_xml(cb)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda b: _code_batch(project_id, run_id, cb_xml, valid, b), _batches(frags)))

    s.execute(delete(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id))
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
                    stance="against" if a.stance == "against" else "for",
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

def reliability(s: Session, project_id: int, run_id: int | None = None) -> dict:
    """Другий кодувальник (інша модель) на випадковій вибірці, згода по кожному коду."""
    cb = current_codebook(s, project_id)
    frags = fragments(s, project_id, limit=100000)
    rnd = random.Random(project_id * 7 + 1)
    sample = rnd.sample(frags, min(RELIABILITY_SAMPLE, len(frags)))
    valid = {c["id"] for c in cb.codes}
    out = _code_batch(project_id, run_id, codebook_xml(cb), valid, sample, role=ModelRole.SKEPTIC, task="coding.reliability")
    second: dict[str, set[str]] = defaultdict(set)
    for fc in out.fragments:
        second[fc.fragment_id] |= {a.code_id for a in fc.assignments if a.code_id in valid and a.stance != "against"}
    first: dict[str, set[str]] = defaultdict(set)
    codes_in_sample = {f["code"] for f in sample}
    for r in s.scalars(select(CodeAssignmentRow).where(CodeAssignmentRow.project_id == project_id,
                                                       CodeAssignmentRow.verbatim.is_(True))):
        if r.fragment_code in codes_in_sample and r.stance != "against":
            first[r.fragment_code].add(r.code_id)

    per_code, units = {}, []
    for code in sorted(valid):
        a = [code in first[f] for f in codes_in_sample]
        b = [code in second[f] for f in codes_in_sample]
        if not any(a) and not any(b):
            continue
        k = cohen_kappa(a, b)
        per_code[code] = {"kappa": round(k, 3), "band": landis_koch_band(k), "recode": needs_recode(k),
                          "main": sum(a), "second": sum(b)}
        units.extend([[x, y] for x, y in zip(a, b)])
    alpha = krippendorff_alpha_nominal(units) if units else 0.0
    s.add(ReliabilityRunRow(project_id=project_id, n_fragments=len(sample), alpha=alpha, per_code=per_code))
    s.commit()
    return {"alpha": alpha, "per_code": per_code}
