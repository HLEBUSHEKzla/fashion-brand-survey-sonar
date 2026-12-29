"""Рішення тем: три способи завершити, версії і позначка «перегляньте» там, де на рішенні щось тримається."""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers
from app.modules.journey.application.setup import participants, project_steps
from app.modules.journey.domain.template import GROUNDS, OUTCOMES, Topic
from app.modules.journey.infrastructure.models import AnswerRow, DecisionRow
from app.modules.journey.infrastructure.templates import dependency_names
from app.shared.db import utcnow
from app.shared.events import publish

NIGHT = timedelta(hours=8)


class NotYet(ValueError):
    """Діяти ще рано: спершу щось треба зробити або пояснити."""


def current(s: Session, project_id: int, step: int | None = None) -> list[DecisionRow]:
    q = select(DecisionRow).where(DecisionRow.project_id == project_id, DecisionRow.current.is_(True)).order_by(DecisionRow.step, DecisionRow.id)
    return list(s.scalars(q.where(DecisionRow.step == step) if step is not None else q))


def by_slot(s: Session, project_id: int, slot: str, outcome: str | None = "agreed") -> DecisionRow | None:
    return next((d for d in current(s, project_id) if d.slot == slot and (outcome is None or d.outcome == outcome)), None)


def lines(text: str) -> list[str]:
    """Перелік, записаний по рядку на думку."""
    return [x for x in (re.sub(r"^\s*(?:[-–—•*]|\d+[.)])\s*", "", row).strip() for row in text.splitlines()) if x]


def aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def out(d: DecisionRow, names: dict[int, str] | None = None) -> dict:
    return {"id": d.id, "step": d.step, "topic_id": d.topic_id, "slot": d.slot, "outcome": d.outcome, "outcome_label": OUTCOMES[d.outcome],
            "statement": d.statement, "option": d.option, "reason": d.reason, "ground": d.ground, "ground_label": GROUNDS[d.ground],
            "refs": d.refs, "objections": d.objections, "version": d.version, "current": d.current, "stale": d.stale or [],
            "by": (names or {}).get(d.decided_by, ""), "created_at": aware(d.created_at).isoformat()}


def _dependents(s: Session, project_id: int, key: str) -> list[tuple[Topic, DecisionRow]]:
    topics = {t.id: t for x in project_steps(s, project_id).values() for t in x.topics}
    return [(topics[d.topic_id], d) for d in current(s, project_id)
            if d.topic_id in topics and key in topics[d.topic_id].needs and d.outcome == "agreed"]


def mark_changed(s: Session, project_id: int, key: str, because: str, skip: str | None = None) -> list[dict]:
    """Позначає залежні рішення «перегляньте». Нічого не стирає і не переписує."""
    touched = []
    for topic, d in _dependents(s, project_id, key):
        if topic.id == skip:
            continue
        note = {"key": key, "name": dependency_names()[key], "because": because, "at": utcnow().isoformat()}
        d.stale = [x for x in (d.stale or []) if x["key"] != key] + [note]
        touched.append({"topic_id": topic.id, "title": topic.title, "step": d.step})
    s.commit()
    return touched


def opinions(s: Session, project_id: int, step: int, topic_id: str) -> list[AnswerRow]:
    return [a for a in answers.rows_of(s, project_id, step) if a.question_id == f"opinion:{topic_id}" and a.sent]


def decide(s: Session, project_id: int, n: int, topic_id: str, user_id: int, body: dict, stops: list[dict] | None = None) -> dict:
    step = answers.step_of(s, project_id, n)
    topic = step.topic(topic_id)
    if topic is None:
        raise KeyError(topic_id)
    outcome, statement, option, reason = body["outcome"], body.get("statement", "").strip(), body.get("option", ""), body.get("reason", "").strip()
    if outcome not in OUTCOMES:
        raise ValueError("Тему завершують одним із трьох способів: домовились, перевіримо, повернемось")
    if outcome != "later" and not statement and not topic.decision:
        raise ValueError("Запишіть одним реченням, про що домовились")
    if topic.decision and outcome == "agreed":
        chosen = next((o for o in topic.options if o.id == option), None)
        if chosen is None:
            raise ValueError("Оберіть один із варіантів рішення")
        if not reason:
            raise ValueError("Запишіть причину: за пів року вона знадобиться більше, ніж саме рішення")
        silent = {p["user_id"] for p in participants(s, project_id)} - {a.user_id for a in opinions(s, project_id, n, topic_id)}
        if silent:
            raise NotYet("Спершу кожен пише свою думку, потім вирішуєте разом")
        statement = statement or chosen.t
    if stops and outcome == "agreed":
        raise NotYet("Є «стоп», який треба зняти або пояснити: " + "; ".join(h["text"] for h in stops))
    before = next((d for d in current(s, project_id, n) if d.topic_id == topic_id), None)
    row = DecisionRow(project_id=project_id, step=n, topic_id=topic_id, slot=topic.slot, outcome=outcome, statement=statement, option=option,
                      reason=reason, ground=body.get("ground") or topic.ground, refs=body.get("refs") or [], objections=body.get("objections") or [],
                      version=(before.version + 1 if before else 1), current=True, stale=[], decided_by=user_id)
    if row.ground not in GROUNDS:
        raise ValueError("Невідома підстава")
    if before:
        before.current = False
    s.add(row)
    s.commit()
    affected = []
    if topic.gives and before and (before.statement, before.option, before.outcome) != (row.statement, row.option, row.outcome):
        affected = mark_changed(s, project_id, topic.gives, f"змінилось рішення «{topic.title}»", skip=topic_id)
    if outcome == "check" or (outcome == "agreed" and topic.slot == "audience" and topic.many):
        for text in lines(statement) if topic.many else [statement]:
            publish(s, "HypothesisProposed", {"project_id": project_id, "text": text, "step": n, "topic": topic.title})
    publish(s, "JourneyDecided", {"project_id": project_id, "step": n, "topic_id": topic_id, "slot": topic.slot, "outcome": outcome})
    chosen = next((o for o in topic.options if o.id == option), None)
    return {**out(row), "affected": affected, "back": chosen.back if chosen else None}


def keep(s: Session, project_id: int, decision_id: int, user_id: int, reason: str) -> dict:
    """Переглянули й лишили як є. Причина стає частиною історії."""
    d = s.get(DecisionRow, decision_id)
    if d is None or d.project_id != project_id or not d.current:
        raise KeyError(decision_id)
    if not reason.strip():
        raise ValueError("Напишіть, чому рішення лишається")
    names = ", ".join(x["name"] for x in d.stale or [])
    d.reason = f"{d.reason}\nПереглянуто після зміни ({names}): {reason.strip()}".strip()
    d.stale = []
    s.commit()
    return out(d)


def history(s: Session, project_id: int, topic_id: str) -> list[dict]:
    names = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    rows = s.scalars(select(DecisionRow).where(DecisionRow.project_id == project_id, DecisionRow.topic_id == topic_id).order_by(DecisionRow.version.desc()))
    return [out(d, names) for d in rows]


def returns(s: Session, project_id: int, step: int) -> list[dict]:
    """Теми, відкладені раніше, без яких на цьому кроці вже не можна."""
    steps = project_steps(s, project_id)
    result = []
    for d in current(s, project_id):
        if d.outcome != "later" or d.step >= step:
            continue
        topic = steps[d.step].topic(d.topic_id)
        if topic is None:
            continue
        needed = min((x.n for x in steps.values() if x.n > d.step and topic.gives and any(topic.gives in t.needs for t in x.topics)), default=d.step + 1)
        if needed <= step:
            result.append({"topic_id": d.topic_id, "title": topic.title, "step": d.step, "note": d.statement})
    return result


def slept(d: DecisionRow | None) -> bool:
    return bool(d) and utcnow() - aware(d.created_at) >= NIGHT
