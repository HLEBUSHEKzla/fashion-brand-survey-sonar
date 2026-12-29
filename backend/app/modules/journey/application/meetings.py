"""Зустріч: одна тема за раз. Спершу те, де згодні, потім розбіжності, точка рішення остання."""
import logging

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, decisions, facts, hints, sheets
from app.modules.journey.application.setup import participants, project_steps
from app.modules.journey.domain.template import Step, Topic
from app.modules.journey.infrastructure.models import MeetingRow
from app.modules.llm.api import BudgetExceeded, LLMOutputError, LLMUnavailable, ModelRole, documents_block, get_gateway, rough_price
from app.modules.methods.api import is_verbatim
from app.shared.db import utcnow
from app.shared.events import publish
from app.shared.prompts import load_prompt

log = logging.getLogger("sonar.journey")
MODEL_ERRORS = (BudgetExceeded, LLMOutputError, LLMUnavailable)


class Quoted(BaseModel):
    who: str = Field(description="Перший, Другий тощо, як у матеріалах")
    quote: str = Field(description="дослівно з відповіді цієї людини")


class TopicView(BaseModel):
    topic_id: str
    verdict: str = Field(description="agree — думки збігаються, differ — розходяться")
    quotes: list[Quoted] = Field(description="для differ дві дослівні цитати від різних людей")
    note: str = Field(description="одне нейтральне речення: у чому саме розбіжність або згода")
    only_one: list[Quoted] = Field(default=[], description="важливе, що помітила лише одна людина")


class CompareOut(BaseModel):
    topics: list[TopicView]


class Challenge(BaseModel):
    topic_id: str
    question: str = Field(description="одне незручне запитання до відповіді")
    quote: str = Field(description="дослівний уривок відповіді, до якого запитання")


class ChallengeOut(BaseModel):
    topics: list[Challenge]


class Objection(BaseModel):
    text: str = Field(description="одне речення: чому це рішення може виявитися помилкою")
    quote: str = Field(description="дослівний уривок з матеріалів, на якому тримається заперечення")


class ObjectionsOut(BaseModel):
    objections: list[Objection]


def last(s: Session, project_id: int, n: int) -> MeetingRow | None:
    return s.scalar(select(MeetingRow).where(MeetingRow.project_id == project_id, MeetingRow.step == n).order_by(MeetingRow.id.desc()))


def _choice_view(topic: Topic, step: Step, shown: dict[str, list[dict]]) -> dict | None:
    """Відповіді з варіантами порівнює код: що обрали всі, а що лише дехто."""
    picked: dict[str, set[str]] = {}
    for qid in topic.questions:
        q = step.question(qid)
        if q and q.kind == "choice":
            names = {o.id: o.t for o in q.options}
            for a in shown.get(qid, []):
                picked.setdefault(a["who"], set()).update(names.get(x, str(x)) for x in (a["value"] or []))
    if len(picked) < 2:
        return None
    sets = list(picked.values())
    common, everything = set.intersection(*sets), set.union(*sets)
    agree = len(common) * 2 >= len(everything)
    note = f"Збіглося: {', '.join(sorted(common))}." if common else "Жодного спільного вибору."
    return {"verdict": "agree" if agree else "differ", "quotes": [], "note": note,
            "only_one": [{"who": w, "quote": ", ".join(sorted(x - common))} for w, x in picked.items() if x - common]}


def _answers_block(step: Step, shown: dict[str, list[dict]], topics: list[Topic]) -> str:
    said = [{"topic": t.id, "about": t.title, "who": a["who"], "question": step.question(qid).text.replace('"', "'"), "text": a["text"]}
            for t in topics for qid in t.questions for a in shown.get(qid, []) if not a["unknown"]]
    return documents_block(said) if said else ""


def _compare(s: Session, project_id: int, step: Step) -> dict[str, dict]:
    shown = answers.visible(s, project_id, step, None)
    views, rest = {}, []
    for t in step.topics:
        by_code = _choice_view(t, step, shown)
        if by_code:
            views[t.id] = by_code
        elif any(not a["unknown"] for q in t.questions for a in shown.get(q, [])):
            rest.append(t)
    block = _answers_block(step, shown, rest)
    if not block:
        return views
    said = {(qid, a["who"]): a["text"] for qid, rows in shown.items() for a in rows}
    spoken = lambda t, who: "\n".join(v for (qid, w), v in said.items() if w == who and qid in t.questions)  # noqa: E731
    solo = len(participants(s, project_id)) < 2
    try:
        system, _ = load_prompt("journey", "challenge" if solo else "compare")
        res = get_gateway().run(task="journey.challenge" if solo else "journey.compare", system=system, user=block + "\nВідповідай за схемою.",
                                schema=ChallengeOut if solo else CompareOut, effort="medium", max_tokens=8000, project_id=project_id,
                                **({"role": ModelRole.SKEPTIC} if solo else {}))
    except MODEL_ERRORS as exc:
        log.warning("Порівняння відповідей не вдалося: %s", exc)
        return views | {t.id: {"verdict": "unknown", "quotes": [], "only_one": [], "note": "Порівняти автоматично не вдалося. Прочитайте відповіді самі."} for t in rest}
    by_id = {t.id: t for t in rest}
    for v in res.parsed.topics:
        t = by_id.get(v.topic_id)
        if t is None:
            continue
        if solo:
            if is_verbatim(v.quote, spoken(t, "Перший"), case_sensitive=False):
                views[t.id] = {"verdict": "solo", "quotes": [{"who": "Перший", "quote": v.quote}], "only_one": [], "note": v.question.strip()}
            continue
        true = lambda q: is_verbatim(q.quote, spoken(t, q.who), case_sensitive=False)  # noqa: E731, B023
        quotes = [q.model_dump() for q in v.quotes if true(q)]
        verdict = v.verdict if v.verdict in ("agree", "differ") else "unknown"
        if verdict == "differ" and len({q["who"] for q in quotes}) < 2:
            verdict, quotes = "unknown", []  # розбіжність без двох дослівних цитат не показуємо
        views[t.id] = {"verdict": verdict, "quotes": quotes, "note": v.note.strip() if verdict != "unknown" else "",
                       "only_one": [q.model_dump() for q in v.only_one if true(q)]}
    return views


def order_topics(step: Step, views: dict[str, dict]) -> list[str]:
    ordinary = [t for t in step.topics if not t.decision]
    agree = [t.id for t in ordinary if views.get(t.id, {}).get("verdict") == "agree"]
    return agree + [t.id for t in ordinary if t.id not in agree] + [t.id for t in step.topics if t.decision]


def price(s: Session, project_id: int, n: int) -> float:
    step = answers.step_of(s, project_id, n)
    return rough_price(sum(len(a["text"]) for rows in answers.visible(s, project_id, step, None).values() for a in rows) + 2500, 1500)


def start(s: Session, project_id: int, n: int) -> MeetingRow:
    step = answers.step_of(s, project_id, n)
    m = last(s, project_id, n)
    if m and m.closed_at is None:
        return m
    ready = [p for p in participants(s, project_id) if answers.has_sent(s, project_id, step, p["user_id"])]
    if step.questions and not ready:
        raise ValueError("Спершу хоча б хтось має відповісти на запитання")
    publish(s, "MeetingStarting", {"project_id": project_id, "step": n})
    views = _compare(s, project_id, step)
    m = MeetingRow(project_id=project_id, step=n, views=views, order=order_topics(step, views), position=0)
    s.add(m)
    s.commit()
    return m


def move(s: Session, project_id: int, n: int, position: int) -> None:
    m = last(s, project_id, n)
    if m is None or m.closed_at is not None:
        raise KeyError(n)
    m.position = min(max(0, position), len(m.order) - 1)
    s.commit()


def close(s: Session, project_id: int, n: int) -> None:
    m = last(s, project_id, n)
    if m is None:
        raise KeyError(n)
    m.closed_at = utcnow()
    s.commit()


def near_archetypes(step: Step, topic: Topic, shown: dict[str, list[dict]]) -> list[dict]:
    """Три найближчі архетипи і вибори, які до них привели. Рахує код: скільки натяків дали відповіді."""
    led: dict[str, list[dict]] = {}
    for q in (step.question(x) for x in topic.questions):
        if q is None or q.kind != "choice":
            continue
        for o in q.options:
            who = [a["who"] for a in shown.get(q.id, []) if o.id in (a["value"] or [])]
            for name in o.a if who else []:
                led.setdefault(name, []).append({"text": o.t, "who": who})
    order = sorted(led.items(), key=lambda x: (-sum(len(r["who"]) for r in x[1]), x[0]))
    return [{"name": n, "about": step.archetypes.get(n, ""), "because": because} for n, because in order[:3]]


def _topic(s: Session, project_id: int, step: Step, t: Topic, m: MeetingRow, user_id: int, shown: dict, step_hints: list[dict]) -> dict:
    people = participants(s, project_id)
    decided = next((d for d in decisions.current(s, project_id, step.n) if d.topic_id == t.id), None)
    names = {p["user_id"]: p["name"] for p in people}
    out = {"id": t.id, "title": t.title, "ask": t.ask, "helper": t.helper, "many": t.many, "night": t.night, "ground": t.ground,
           "sheet": sheets.view(s, project_id, t.sheet) if t.sheet else None,
           "answers": [{"question": step.question(q).text, "question_id": q, "items": shown.get(q, [])} for q in t.questions if shown.get(q)],
           "view": m.views.get(t.id), "hints": [h for h in step_hints if h["topic"] == t.id][:hints.ON_SCREEN],
           "decision": decisions.out(decided, names) if decided else None, "point": t.decision, "options": [{"id": o.id, "text": o.t} for o in t.options],
           "archetypes": near_archetypes(step, t, shown) if t.helper == "archetypes" else []}
    if t.decision:
        given = decisions.opinions(s, project_id, step.n, t.id)
        mine = next((a for a in answers.rows_of(s, project_id, step.n, user_id) if a.question_id == f"opinion:{t.id}"), None)
        done = {a.user_id for a in given}
        everyone = {p["user_id"] for p in people} <= done
        out["opinions"] = {"mine": answers.own_out(mine), "waiting": [p["name"] for p in people if p["user_id"] not in done], "open": everyone,
                           "items": [{"who": names.get(a.user_id, "Учасник"), "text": a.text, "option": (a.value or {}).get("option", "")} for a in given] if everyone else []}
        # картину «за» і «проти» відкриваємо лише після того, як кожен написав свою думку
        out["evidence"] = facts.evidence(s, project_id, t.decision) if everyone else None
        out["stops"] = [h for h in step_hints if h["level"] == "stop" and h["blocks"] == t.id]
        out["price"] = rough_price(6000, 1000)
    return out


def view(s: Session, project_id: int, n: int, user_id: int) -> dict | None:
    m = last(s, project_id, n)
    if m is None:
        return None
    step = answers.step_of(s, project_id, n)
    shown = answers.visible(s, project_id, step, None)
    step_hints = hints.for_step(s, project_id, n)
    order = [t for t in m.order if step.topic(t)] + [t.id for t in step.topics if t.id not in m.order]
    done = {d.topic_id: d.outcome for d in decisions.current(s, project_id, n)}
    return {"step": n, "title": step.title, "position": m.position, "closed": m.closed_at is not None,
            "order": [{"id": t, "title": step.topic(t).title, "outcome": done.get(t)} for t in order],
            "topic": _topic(s, project_id, step, step.topic(order[m.position]), m, user_id, shown, step_hints),
            "people": [{"label": p["label"], "name": p["name"]} for p in participants(s, project_id)]}


def give_opinion(s: Session, project_id: int, n: int, topic_id: str, user_id: int, text: str, option: str) -> None:
    if len(text.strip()) < 3:
        raise ValueError("Напишіть свою думку хоча б одним реченням")
    answers.save(s, project_id, n, f"opinion:{topic_id}", user_id, {"text": text.strip(), "value": {"option": option}})
    row = next(a for a in answers.rows_of(s, project_id, n, user_id) if a.question_id == f"opinion:{topic_id}")
    row.sent = True
    s.commit()


def object_to(s: Session, project_id: int, n: int, topic_id: str) -> list[dict]:
    """Заперечення від окремої моделі. Вона не бачить думок засновників, лише саме питання й докази."""
    step = answers.step_of(s, project_id, n)
    t = step.topic(topic_id)
    m = last(s, project_id, n)
    if t is None or not t.decision or m is None:
        raise KeyError(topic_id)
    picture = facts.evidence(s, project_id, t.decision)
    docs = [{"title": f"{side}: {x.get('source', '')}", "text": x["text"]} for side, key in (("За", "for"), ("Проти", "against"), ("Запас міцності", "margins")) for x in picture[key]]
    docs += [{"title": "Вказівка Сонара", "text": h["text"]} for h in hints.for_step(s, project_id, n) if h["by"] == "code"]
    docs += facts.texts(s, project_id, n)
    if not docs:
        raise ValueError("Ще немає даних, на яких можна будувати заперечення")
    system, _ = load_prompt("journey", "objections")
    options = "; ".join(o.t for o in t.options)
    user = f"<decision>\n{t.title}. {t.ask}\nВаріанти: {options}\n</decision>\n{documents_block(hints.numbered(docs))}\nЗапереч за схемою."
    res = get_gateway().run(task="journey.objections", system=system, user=user, schema=ObjectionsOut, role=ModelRole.SKEPTIC, effort="medium",
                            max_tokens=5000, project_id=project_id)
    read = "\n".join(x["text"] for x in docs)
    found = [o.model_dump() for o in res.parsed.objections if is_verbatim(o.quote, read, case_sensitive=False)]
    m.views = {**m.views, t.id: {**(m.views.get(t.id) or {"verdict": "unknown", "quotes": [], "only_one": [], "note": ""}), "objections": found}}
    s.commit()
    return found


def objections_to(s: Session, project_id: int, n: int, topic_id: str) -> list[dict]:
    m = last(s, project_id, n)
    return ((m.views.get(topic_id) or {}).get("objections") or []) if m else []


def summary(s: Session, project_id: int, n: int) -> dict:
    """Пів сторінки після зустрічі. Складається лише з ухваленого."""
    step = answers.step_of(s, project_id, n)
    rows = decisions.current(s, project_id, n)
    pick = lambda outcome: [{"title": step.topic(d.topic_id).title, "text": d.statement, "reason": d.reason, "ground": decisions.out(d)["ground_label"]}  # noqa: E731
                            for d in rows if d.outcome == outcome and step.topic(d.topic_id)]
    agreed, check, later = pick("agreed"), pick("check"), pick("later")
    text = [f"Зустріч {n}. {step.title}"]
    for title, items in (("Домовились", agreed), ("Перевіряємо", check), ("Повернемось", later)):
        if items:
            text += ["", title + ":"] + [f"• {i['title']}: {i['text']}" if i["text"] else f"• {i['title']}" for i in items]
    text += ["", "До наступної зустрічі:", f"• {step.after.out}", f"• Повернутися з: {step.after.back}", f"• Досить, коли: {step.after.enough}"]
    if step.after.early:
        text.append(f"• Почати вже зараз, бо довго: {step.after.early}")
    return {"step": n, "title": step.title, "agreed": agreed, "check": check, "later": later, "after": step.after.model_dump(), "copy": "\n".join(text)}
