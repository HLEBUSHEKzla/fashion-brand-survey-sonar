"""Вказівки: код рахує умову на фактах, модель помічає зміст і мусить показати дослівну цитату."""
import hashlib
import json
import re

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, sheets
from app.modules.journey.application.decisions import current
from app.modules.journey.application.facts import gather, texts
from app.modules.journey.application.setup import participants, project_steps
from app.modules.journey.domain import expr
from app.modules.journey.domain.template import GROUNDS, Hint, Step
from app.modules.journey.domain.wording import fill
from app.modules.journey.infrastructure.models import CheckRunRow, DismissedHintRow, FindingRow
from app.modules.llm.api import documents_block, get_gateway, rough_price
from app.modules.methods.api import is_verbatim
from app.shared.prompts import load_prompt

LEVELS = {"stop": ("Стоп", 0), "warn": ("Увага", 1), "note": ("Знати", 2)}
ON_SCREEN = 3
# слова, які оголошує сам текст вказівки, а не умова
_FIELD = r"\{(\w+)"


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:32]


def numbered(docs: list[dict]) -> list[dict]:
    """Матеріали для моделі: заголовок іде в атрибут, тому лапки в ньому небажані."""
    return [{"id": i, "title": d["title"].replace('"', "'"), "text": d["text"]} for i, d in enumerate(docs, 1)]


def used_facts(h: Hint, facts: dict) -> dict:
    keys = (expr.names(h.when) if h.when else set()) | set(re.findall(_FIELD, h.text))
    return {k: facts.get(k) for k in sorted(keys - {"True"})}


def _out(h: Hint, text: str, basis: str, extra: dict | None = None) -> dict:
    return {"code": h.id, "level": h.level, "level_label": LEVELS[h.level][0], "topic": h.topic, "text": text, "why": h.why, "source": h.source,
            "do": h.do, "to": h.to, "blocks": h.blocks, "cost": h.cost, "by": h.by, "basis": basis, **(extra or {})}


def _gaps(step_n: int, steps: dict[int, Step], facts: dict) -> list[dict]:
    """Кроки не замкнені: пропущене стає вказівкою, а не забороною. Коли пізніший крок питає про те саме, двічі не нагадуємо."""
    out = []
    asks = {n: [expr.names(m.when) for m in steps[n].minimum] for n in range(1, step_n + 1)}
    for n in range(1, step_n):
        again = [a for k in range(n + 1, step_n + 1) for a in asks[k]]
        lack = [m.text for m, about in zip(steps[n].minimum, asks[n]) if about not in again and not expr.true(m.when, facts)]
        if lack:
            h = Hint(id=f"Ш.{n}", by="code", level="warn", cost=4 + (n == 2) * 3, when="True", to=f"step:{n}", do="Повернутися до кроку",
                     text=f"На кроці «{steps[n].title}» бракує: {', '.join(lack)}. Те, що далі, стоїть і на цьому.",
                     why="Пропущене зазвичай повертається, коли виправляти вже дорого.", source=f"мінімум кроку {n}")
            out.append(_out(h, h.text, digest(lack)))
    return out


def materials(s: Session, project_id: int, step: Step) -> list[dict]:
    """Усе, що модель може прочитати про крок. Закритих відповідей тут немає."""
    docs, made = [], {d.topic_id for d in current(s, project_id) if d.outcome != "later"}
    talked = {q for t in step.topics if t.id in made for q in t.questions}  # домовились — далі читаємо рішення, а не чернетки до нього
    for qid, rows in answers.visible(s, project_id, step, None).items():
        if qid in talked:
            continue
        for a in rows:
            if not a["unknown"]:
                docs.append({"title": f"{a['who']} засновник, «{step.question(qid).text}»", "text": a["text"]})
    for d in current(s, project_id):
        if d.outcome != "later" and d.statement and (d.step == step.n or d.slot in ("idea", "audience", "character", "limits", "proposition", "positioning")):
            docs.append({"title": f"Рішення «{d.slot}», {GROUNDS[d.ground]}", "text": d.statement})
    for sheet in step.sheets + ([x for x in project_steps(s, project_id)[3].sheets] if step.n > 3 else []):
        data = sheets.get(s, project_id, sheet.id)
        labels = {f.id: f.label for f in sheet.fields}
        rows = data if isinstance(data, list) else [data]
        body = "\n".join("; ".join(f"{labels.get(k, k)}: {v}" for k, v in r.items()) for r in rows if r)
        if body:
            docs.append({"title": f"Таблиця «{sheet.title}»", "text": body})
    return docs + texts(s, project_id, step.n)


def for_step(s: Session, project_id: int, n: int, viewer_id: int | None = None, facts: dict | None = None) -> list[dict]:
    """Усі чинні вказівки кроку, найважливіша перша. Відхилені не повертаються, доки не змінилися дані."""
    steps = project_steps(s, project_id)
    step = steps[n]
    facts = gather(s, project_id, viewer_id) if facts is None else facts
    found = _gaps(n, steps, facts)
    for h in step.hints:
        if h.when and expr.true(h.when, facts):
            used = used_facts(h, facts)
            found.append(_out(h, fill(h.text, facts), digest(used), {"facts": used}))
    by_code = {h.id: h for h in step.hints}
    rows = list(s.scalars(select(FindingRow).where(FindingRow.project_id == project_id, FindingRow.step == n).order_by(FindingRow.id)))
    if rows:
        read = "\n".join(d["text"] for d in materials(s, project_id, step))
        for f in rows:
            h = by_code.get(f.code)
            if h and is_verbatim(f.quote, read, case_sensitive=False):  # виправили текст — вказівка зникає сама
                found.append(_out(h, h.text, digest(f.quote), {"quote": f.quote, "note": f.note}))
    dismissed = {(d.code, d.basis) for d in s.scalars(select(DismissedHintRow).where(DismissedHintRow.project_id == project_id))}
    alive = [h for h in found if (h["code"], h["basis"]) not in dismissed]
    return sorted(alive, key=lambda h: (LEVELS[h["level"]][1], -h["cost"], h["code"]))


def stops_for(s: Session, project_id: int, n: int, topic_id: str, statement: str = "") -> list[dict]:
    """Що не дає ухвалити рішення. Якщо нове формулювання саме усуває причину, «стоп» не заважає його записати."""
    mine = lambda facts=None: [h for h in for_step(s, project_id, n, None, facts) if h["level"] == "stop" and h["blocks"] == topic_id]  # noqa: E731
    now = mine()
    topic = project_steps(s, project_id)[n].topic(topic_id)
    if not now or not statement or topic is None:
        return now
    after = {h["code"] for h in mine(gather(s, project_id, None, {topic.slot: statement}))}
    return [h for h in now if h["code"] in after]


def dismiss(s: Session, project_id: int, n: int, code: str, user_id: int, reason: str) -> None:
    if len(reason.strip()) < 3:
        raise ValueError("Напишіть коротко, чому вам і так добре. За пів року це буде корисно")
    hint = next((h for h in for_step(s, project_id, n, user_id) if h["code"] == code), None)
    if hint is None:
        raise KeyError(code)
    s.add(DismissedHintRow(project_id=project_id, code=code, basis=hint["basis"], facts=hint.get("facts") or {"text": hint["text"]},
                           reason=reason.strip(), user_id=user_id))
    s.commit()


def dismissed(s: Session, project_id: int, n: int) -> list[dict]:
    """Відхилене не зникає безслідно: видно, що саме і з якою причиною."""
    texts_by = {h.id: h.text for h in project_steps(s, project_id)[n].hints}
    people = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    rows = s.scalars(select(DismissedHintRow).where(DismissedHintRow.project_id == project_id).order_by(DismissedHintRow.id.desc()))
    return [{"code": d.code, "text": fill(texts_by[d.code], d.facts or {}), "reason": d.reason, "by": people.get(d.user_id, ""),
             "at": d.created_at.isoformat()} for d in rows if d.code in texts_by]


class Finding(BaseModel):
    check_id: str
    quote: str = Field(description="дослівна цитата з матеріалу, на яку вказує зауваження")
    second_quote: str = Field(default="", description="друга дослівна цитата, якщо зауваження про суперечність")
    note: str = Field(description="одне речення: що саме не сходиться")


class HintsOut(BaseModel):
    findings: list[Finding]


def _model_checks(s: Session, project_id: int, step: Step) -> list[Hint]:
    pair = len(participants(s, project_id)) > 1
    return [h for h in step.hints if h.by == "model" and h.check and (pair or not h.pair)]


def model_state(s: Session, project_id: int, n: int) -> dict:
    """Чи читала модель цей крок у теперішньому вигляді і скільки коштуватиме прочитати."""
    step = project_steps(s, project_id)[n]
    checks, docs = _model_checks(s, project_id, step), materials(s, project_id, step)
    if not checks or not docs:
        return {"needed": False, "price": 0.0}
    last = s.scalar(select(CheckRunRow).where(CheckRunRow.project_id == project_id, CheckRunRow.step == n).order_by(CheckRunRow.id.desc()))
    return {"needed": last is None or last.basis != digest(docs), "price": rough_price(sum(len(d["text"]) for d in docs) + 3000, 1200)}


def check_with_model(s: Session, project_id: int, n: int) -> list[dict]:
    """Один виклик на крок. Зауваження без дослівної цитати відкидає код."""
    step = project_steps(s, project_id)[n]
    checks, docs = _model_checks(s, project_id, step), materials(s, project_id, step)
    basis = digest(docs)
    if not checks or not docs or not model_state(s, project_id, n)["needed"]:
        return for_step(s, project_id, n)
    system, _ = load_prompt("journey", "hints")
    listing = "\n".join(f'<check id="{h.id}">{h.check}</check>' for h in checks)
    user = f"<checks>\n{listing}\n</checks>\n{documents_block(numbered(docs))}\nЗнайди лише те, що справді видно в матеріалах."
    res = get_gateway().run(task="journey.hints", system=system, user=user, schema=HintsOut, effort="medium", max_tokens=6000, project_id=project_id)
    read, known = "\n".join(d["text"] for d in docs), {h.id for h in checks}
    s.execute(delete(FindingRow).where(FindingRow.project_id == project_id, FindingRow.step == n))
    seen = set()
    for f in res.parsed.findings:
        ok = f.check_id in known and f.check_id not in seen and is_verbatim(f.quote, read, case_sensitive=False)
        if ok and (not f.second_quote or is_verbatim(f.second_quote, read, case_sensitive=False)):
            seen.add(f.check_id)
            note = f.note.strip() + (f" Порівняйте: «{f.second_quote.strip()}»" if f.second_quote else "")
            s.add(FindingRow(project_id=project_id, step=n, code=f.check_id, quote=f.quote.strip(), note=note))
    s.add(CheckRunRow(project_id=project_id, step=n, basis=basis))
    s.commit()
    return for_step(s, project_id, n)


def rejected_share(s: Session, project_id: int) -> list[dict]:
    """Які вказівки відхиляють: ту, яку відхиляють завжди, варто прибрати з шаблону."""
    count: dict[str, int] = {}
    for d in s.scalars(select(DismissedHintRow).where(DismissedHintRow.project_id == project_id)):
        count[d.code] = count.get(d.code, 0) + 1
    return [{"code": k, "dismissed": v} for k, v in sorted(count.items(), key=lambda x: -x[1])]
