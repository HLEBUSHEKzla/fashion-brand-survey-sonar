"""Підготовка: кожен відповідає сам. Чужу відповідь сервер віддає лише після того, як надіслано власну."""
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application.setup import is_host, participants, project_steps
from app.modules.journey.domain.template import Question, Step
from app.modules.journey.infrastructure.models import AnswerRow, ForecastRow
from app.modules.llm.api import get_gateway
from app.shared.events import publish
from app.shared.prompts import load_prompt

MAX_CLARIFY = 3  # більше трьох уточнень за раз — уже допит


def step_of(s: Session, project_id: int, n: int) -> Step:
    step = project_steps(s, project_id).get(n)
    if step is None:
        raise KeyError(n)
    return step


def rows_of(s: Session, project_id: int, step: int | None = None, user_id: int | None = None) -> list[AnswerRow]:
    q = select(AnswerRow).where(AnswerRow.project_id == project_id).order_by(AnswerRow.user_id, AnswerRow.id)
    if step is not None:
        q = q.where(AnswerRow.step == step)
    if user_id is not None:
        q = q.where(AnswerRow.user_id == user_id)
    return list(s.scalars(q))


def filled(a: AnswerRow | None) -> bool:
    return bool(a and (a.unknown or a.text.strip() or a.value not in (None, [], {}, "")))


def as_text(a: AnswerRow, q: Question | None) -> str:
    """Відповідь звичайними словами: для зустрічі, моделі й книги."""
    v = a.value
    if a.unknown:
        return "Не знаю"
    if q and q.kind == "choice" and isinstance(v, list):
        names = {o.id: o.t for o in q.options}
        return "; ".join([names.get(x, str(x)) for x in v] + ([a.text] if a.text.strip() else []))
    if q and q.kind == "number" and isinstance(v, (int, float)):
        return f"{v:g} {q.unit}".strip() + (f". {a.text}" if a.text.strip() else "")
    if q and q.kind == "forecast" and isinstance(v, list):
        return "; ".join(f"{x.get('statement', '')} ({round(100 * x.get('probability', 0.5))}%)" for x in v if x.get("statement"))
    if q and q.kind == "names" and isinstance(v, list):
        return "; ".join(f"{x.get('name', '')}: {x.get('meaning', '')}".strip(": ") for x in v if x.get("name"))
    return a.text.strip()


def own_out(a: AnswerRow | None) -> dict | None:
    if a is None:
        return None
    return {"text": a.text, "value": a.value, "unknown": a.unknown, "sent": a.sent, "private": a.private,
            "clarify": "" if a.clarified else a.clarify, "updated_at": a.updated_at.isoformat()}


def asked(step: Step, host: bool) -> list[Question]:
    return [q for q in step.questions if host or not q.host]


def prepare(s: Session, project_id: int, n: int, user_id: int) -> dict:
    """Екран підготовки: запитання і лише власні відповіді."""
    step = step_of(s, project_id, n)
    mine = {a.question_id: a for a in rows_of(s, project_id, n, user_id)}
    return {"step": n, "title": step.title, "minutes": step.minutes, "lesson": step.lesson,
            "questions": [{**q.model_dump(exclude={"fact"}), "options": [{"id": o.id, "text": o.t} for o in q.options],
                           "answer": own_out(mine.get(q.id))} for q in asked(step, is_host(s, project_id, user_id))],
            "deeper": [{**d.model_dump(), "answer": own_out(mine.get(d.id))} for d in step.deeper]}


def save(s: Session, project_id: int, n: int, question_id: str, user_id: int, patch: dict) -> dict:
    """Зберігає під час набору. Уже надіслану відповідь теж можна виправити."""
    step = step_of(s, project_id, n)
    q = step.question(question_id)
    if q is None and question_id not in {d.id for d in step.deeper} and not (
            question_id.startswith("opinion:") and step.topic(question_id.removeprefix("opinion:"))):
        raise KeyError(question_id)
    if q and q.host and not is_host(s, project_id, user_id):
        raise PermissionError("На це запитання відповідає ведучий")
    row = s.scalar(select(AnswerRow).where(AnswerRow.project_id == project_id, AnswerRow.question_id == question_id, AnswerRow.user_id == user_id))
    if row is None:
        row = AnswerRow(project_id=project_id, step=n, question_id=question_id, user_id=user_id, text="",
                        private=bool(q and q.private), unknown=False, sent=False, clarify="", clarified=False)
        s.add(row)
    changed = any(k in patch and patch[k] != getattr(row, k) for k in ("text", "value"))
    for k in ("text", "value", "unknown"):
        if k in patch:
            setattr(row, k, patch[k])
    if changed:
        row.unknown = bool(patch.get("unknown", False))
        row.clarified = bool(row.clarify)  # людина вже повернулася до відповіді, удруге не питаємо
    if question_id not in {d.id for d in step.deeper} and q is None:
        row.sent = False  # думка в точці рішення надсилається окремо
    s.commit()
    return own_out(row)


def _missing(step: Step, mine: dict[str, AnswerRow], host: bool) -> list[Question]:
    return [q for q in asked(step, host) if q.part == 1 and not q.host and not filled(mine.get(q.id))]


def send(s: Session, project_id: int, n: int, user_id: int) -> dict:
    step = step_of(s, project_id, n)
    mine = {a.question_id: a for a in rows_of(s, project_id, n, user_id)}
    missing = _missing(step, mine, False)
    if missing:
        raise ValueError(f"Лишилося без відповіді: {len(missing)}. Можна написати «Не знаю»")
    first = not any(a.sent for a in mine.values() if step.question(a.question_id))
    for a in mine.values():
        if filled(a) and not a.question_id.startswith("opinion:"):
            a.sent = True
    if first:
        _forecasts(s, project_id, step, mine, user_id)
    s.commit()
    publish(s, "JourneyAnswersSent", {"project_id": project_id, "step": n})
    return {"sent": True, "waiting": waiting(s, project_id, step)}


def _forecasts(s: Session, project_id: int, step: Step, mine: dict[str, AnswerRow], user_id: int) -> None:
    for q in step.questions:
        a = mine.get(q.id)
        if q.kind == "forecast" and a and isinstance(a.value, list):
            for x in a.value:
                if (x.get("statement") or "").strip():
                    s.add(ForecastRow(project_id=project_id, step=step.n, user_id=user_id, statement=x["statement"].strip(),
                                      probability=min(0.99, max(0.01, float(x.get("probability") or 0.5)))))


def has_sent(s: Session, project_id: int, step: Step, user_id: int) -> bool:
    need = {q.id for q in step.questions if q.part == 1 and not q.host}
    sent = {a.question_id for a in rows_of(s, project_id, step.n, user_id) if a.sent}
    return need <= sent


def waiting(s: Session, project_id: int, step: Step) -> list[dict]:
    """Хто з учасників ще не надіслав."""
    return [p for p in participants(s, project_id) if not has_sent(s, project_id, step, p["user_id"])]


def visible(s: Session, project_id: int, step: Step, viewer_id: int | None) -> dict[str, list[dict]]:
    """Відповіді, які цій людині вже можна бачити. None означає «для зустрічі», без особи глядача.

    Закриту бачить лише автор. Голоси не розкривають, хто голосував.
    """
    people = {p["user_id"]: p for p in participants(s, project_id)}
    # хто не бере участі, той відповіді бачить, лише коли надіслали всі учасники
    allowed = viewer_id is None or (has_sent(s, project_id, step, viewer_id) if viewer_id in people else not waiting(s, project_id, step))
    out: dict[str, list[dict]] = {}
    for a in rows_of(s, project_id, step.n):
        q = step.question(a.question_id)
        if q is None or not filled(a):
            continue
        own = viewer_id is not None and a.user_id == viewer_id
        if not own and (not a.sent or a.private or not allowed or q.kind == "votes"):
            continue
        who = people.get(a.user_id, {"name": "Учасник", "label": "Учасник"})
        out.setdefault(a.question_id, []).append({"user_id": a.user_id, "who": who["label"], "name": who["name"], "text": as_text(a, q),
                                                  "value": a.value, "unknown": a.unknown, "own": own, "private": a.private})
    return out


def open_private(s: Session, project_id: int, question_id: str, user_id: int, opened: bool) -> dict:
    """Автор сам вирішує, чи показати закриту відповідь."""
    row = s.scalar(select(AnswerRow).where(AnswerRow.project_id == project_id, AnswerRow.question_id == question_id, AnswerRow.user_id == user_id))
    if row is None:
        raise KeyError(question_id)
    row.private = not opened
    s.commit()
    return own_out(row)


def open_questions(s: Session, project_id: int, by_step: int | None = None) -> list[dict]:
    """Усі «не знаю» з кроком, на якому без відповіді вже не можна."""
    steps = project_steps(s, project_id)
    people = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    out = []
    for a in rows_of(s, project_id):
        q = steps[a.step].question(a.question_id) if a.step in steps else None
        if not (q and a.unknown and a.sent) or a.private:
            continue
        needed = q.required_by or min(a.step + 1, max(steps))
        if by_step is None or needed <= by_step:
            out.append({"question_id": q.id, "text": q.text, "step": a.step, "needed_at": needed, "who": people.get(a.user_id, "Учасник")})
    return sorted(out, key=lambda x: (x["needed_at"], x["step"]))


def votes(s: Session, project_id: int, question_id: str = "q8.1") -> dict[str, dict]:
    """Таємні голоси за речами: скільки вірить, скільки ні, і причини без імен."""
    out: dict[str, dict] = {}
    for a in s.scalars(select(AnswerRow).where(AnswerRow.project_id == project_id, AnswerRow.question_id == question_id, AnswerRow.sent.is_(True))):
        for item, v in (a.value or {}).items():
            box = out.setdefault(str(item), {"yes": 0, "no": 0, "why": []})
            box["yes" if v.get("vote") == "yes" else "no"] += 1
            if (v.get("why") or "").strip():
                box["why"].append({"vote": v.get("vote"), "text": v["why"].strip()})
    for box in out.values():
        box["why"].sort(key=lambda x: x["text"])  # порядок не має видати, хто писав
    return out


def values_of(s: Session, project_id: int, question_id: str, private: bool = False) -> list[dict]:
    """Надіслані відповіді на одне запитання. Закриті лише для підрахунків, коли це дозволено явно."""
    rows = s.scalars(select(AnswerRow).where(AnswerRow.project_id == project_id, AnswerRow.question_id == question_id, AnswerRow.sent.is_(True)))
    return [{"user_id": a.user_id, "text": a.text, "value": a.value, "private": a.private} for a in rows
            if not a.unknown and (private or not a.private)]


class Clarification(BaseModel):
    question_id: str
    ask: str = Field(description="одне коротке запитання на «ти», без порад і оцінок")


class ClarifyOut(BaseModel):
    items: list[Clarification] = Field(description="лише для розмитих відповідей, не більше трьох")


def clarify(s: Session, project_id: int, n: int, user_id: int) -> list[dict]:
    """Одне уточнення до розмитої відповіді. Закриті відповіді до моделі не йдуть."""
    step = step_of(s, project_id, n)
    rows = {a.question_id: a for a in rows_of(s, project_id, n, user_id)
            if (q := step.question(a.question_id)) and q.kind in ("text", "list") and not a.private and not a.unknown and not a.clarify and a.text.strip()}
    if not rows:
        return []
    system, _ = load_prompt("journey", "clarify")
    user = "\n".join(f'<answer id="{qid}">\n<question>{step.question(qid).text}</question>\n<strong_example>{step.question(qid).strong}</strong_example>\n'
                     f"<text>{a.text}</text>\n</answer>" for qid, a in rows.items())
    res = get_gateway().run(task="journey.clarify", system=system, user=user, schema=ClarifyOut, effort="low", max_tokens=2000, project_id=project_id)
    out = []
    for item in res.parsed.items:
        ask = item.ask.strip()
        if item.question_id in rows and ask.endswith("?") and ask.count("?") == 1 and len(out) < MAX_CLARIFY:
            rows[item.question_id].clarify = ask
            out.append({"question_id": item.question_id, "ask": ask})
    s.commit()
    return out
