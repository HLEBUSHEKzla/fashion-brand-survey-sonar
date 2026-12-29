"""Зустріч: одна тема за раз. Спершу те, де згодні, потім розбіжності, точка рішення остання."""
import logging

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, decisions, facts, grounds, hints, sheets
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
EMPTY_VIEW = {"verdict": "unknown", "quotes": [], "only_one": [], "note": ""}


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


def enter(s: Session, project_id: int, n: int, user_id: int) -> None:
    """На зустрічі видно відповіді всіх, тому двері відкриває власна відповідь. Глядачеві — коли надіслали всі."""
    if answers.may_see(s, project_id, answers.step_of(s, project_id, n), user_id):
        return
    joins = user_id in {p["user_id"] for p in participants(s, project_id)}
    raise decisions.NotYet("Спершу надішли свої відповіді. Тоді відкриються й чужі." if joins else "Зустріч відкриється, коли свої відповіді надішлють усі засновники.")


def _choice_view(topic: Topic, step: Step, shown: dict[str, list[dict]]) -> dict | None:
    """Відповіді з варіантами порівнює код: що обрали всі, а що лише дехто."""
    picked: dict[str, set[str]] = {}
    for qid in topic.questions:
        q = step.question(qid)
        if q and q.kind == "choice":
            names = {o.id: o.t for o in q.options}
            for a in shown.get(qid, []):
                if a["value"]:
                    picked.setdefault(a["who"], set()).update(names.get(x, str(x)) for x in a["value"])
    if not picked:
        return None
    if len(picked) == 1:
        return {**EMPTY_VIEW, "only_one": [{"who": w, "quote": ", ".join(sorted(x))} for w, x in picked.items()]}
    sets = list(picked.values())
    common, everything = set.intersection(*sets), set.union(*sets)
    agree = len(common) * 2 >= len(everything)
    note = f"Збіглося: {', '.join(sorted(common))}." if common else "Жодного спільного вибору."
    return {"verdict": "agree" if agree else "differ", "quotes": [], "note": note,
            "only_one": [{"who": w, "quote": ", ".join(sorted(x - common))} for w, x in picked.items() if x - common]}


def _words(step: Step, topic: Topic, shown: dict[str, list[dict]], solo: bool) -> list[dict]:
    """Відповіді словами, їх порівнює модель. Вибір із варіантів команди сюди не йде, лише дописане своїми словами."""
    said = [(q, a, a["text"] if solo or q.kind != "choice" else a["extra"]) for q in map(step.question, topic.questions) if q for a in shown.get(q.id, []) if not a["unknown"]]
    return [{"topic": topic.id, "about": topic.title, "who": a["who"], "question": q.text.replace('"', "'"), "text": text} for q, a, text in said if text]


def _speakers(topic: Topic, shown: dict[str, list[dict]]) -> set[str]:
    return {a["who"] for q in topic.questions for a in shown.get(q, []) if not a["unknown"]}


def _basis(topic: Topic, shown: dict[str, list[dict]]) -> str:
    """Відбиток відповідей на тему: доки вони ті самі, порівнювати й платити вдруге немає за що."""
    return hints.digest([[q, a["who"], a["text"], a["value"]] for q in topic.questions for a in shown.get(q, [])])


def _todo(step: Step, shown: dict, views: dict[str, dict]) -> list[Topic]:
    """Теми, які ще не порівнювали або де відповіді відтоді змінилися. У старих зустрічах відбитка немає, їх лишаємо."""
    marked = any("basis" in v for v in views.values())
    fresh = lambda t: views[t.id].get("basis", _basis(t, shown)) != _basis(t, shown) if t.id in views else marked or not views  # noqa: E731
    return [t for t in step.topics if _speakers(t, shown) and fresh(t)]


def _for_model(step: Step, topics: list[Topic], shown: dict, solo: bool) -> dict[str, list[dict]]:
    """Модель потрібна там, де словами відповіли щонайменше двоє. Одному засновникові вона ставить запитання."""
    said = {t.id: _words(step, t, shown, solo) for t in topics}
    return {t: xs for t, xs in said.items() if xs and (solo or len({x["who"] for x in xs}) > 1)}


def _join(choice: dict | None, words: dict | None) -> dict:
    """Один висновок про тему з двох половин: вибір порівняв код, слова прочитала модель."""
    both = [x for x in (choice, words) if x]
    if len(both) < 2:
        return both[0] if both else dict(EMPTY_VIEW)
    verdicts = [x["verdict"] for x in both]
    return {"verdict": next((v for v in ("differ", "unknown", "agree") if v in verdicts), "unknown"), "quotes": both[0]["quotes"] + both[1]["quotes"],
            "note": " ".join(x["note"] for x in both if x["note"]), "only_one": both[0]["only_one"] + both[1]["only_one"]}


def _compare(s: Session, project_id: int, step: Step, topics: list[Topic], shown: dict) -> dict[str, dict]:
    solo = len(participants(s, project_id)) < 2
    asked = _for_model(step, topics, shown, solo)
    read = _read(s, project_id, asked, solo) if asked else {}
    views = {}
    for t in topics:
        if not solo and len(_speakers(t, shown)) == 1:
            views[t.id] = {**EMPTY_VIEW, "verdict": "one"}  # одна відповідь — це ще не згода
        elif solo:
            views[t.id] = read.get(t.id) or dict(EMPTY_VIEW)
        else:
            alone = [{"who": x["who"], "quote": x["text"]} for x in _words(step, t, shown, solo)] if t.id not in asked else []
            words = read.get(t.id) if t.id in asked else {**EMPTY_VIEW, "only_one": alone} if alone else None
            choice = _choice_view(t, step, shown)
            views[t.id] = _join(choice, words)
            if choice and alone and choice["verdict"] != "unknown":
                views[t.id]["verdict"] = choice["verdict"]  # слова додав лише хтось один, порівнювати їх ні з чим
        if not views[t.id].pop("failed", False):
            views[t.id]["basis"] = _basis(t, shown)
        else:
            views[t.id]["basis"] = ""  # наступного разу спробуємо ще
    return views


def _read(s: Session, project_id: int, asked: dict[str, list[dict]], solo: bool) -> dict[str, dict]:
    """Один виклик на всі теми. Цитату, якої людина не казала, код відкидає."""
    task = "challenge" if solo else "compare"
    try:
        system, _ = load_prompt("journey", task)
        res = get_gateway().run(task=f"journey.{task}", system=system, user=documents_block([x for xs in asked.values() for x in xs]) + "\nВідповідай за схемою.",
                                schema=ChallengeOut if solo else CompareOut, effort="medium", max_tokens=8000, project_id=project_id,
                                **({"role": ModelRole.SKEPTIC} if solo else {}))
    except MODEL_ERRORS as exc:
        log.warning("Порівняння відповідей не вдалося: %s", exc)
        return {t: {**EMPTY_VIEW, "note": "Порівняти автоматично не вдалося. Прочитайте відповіді самі.", "failed": True} for t in asked}
    out = {}
    for v in res.parsed.topics:
        if v.topic_id not in asked:
            continue
        spoken = lambda who: "\n".join(x["text"] for x in asked[v.topic_id] if x["who"] == who)  # noqa: E731, B023
        if solo:
            if is_verbatim(v.quote, spoken("Перший"), case_sensitive=False):
                out[v.topic_id] = {"verdict": "solo", "quotes": [{"who": "Перший", "quote": v.quote}], "only_one": [], "note": v.question.strip()}
            continue
        true = lambda q: is_verbatim(q.quote, spoken(q.who), case_sensitive=False)  # noqa: E731, B023
        quotes = [q.model_dump() for q in v.quotes if true(q)]
        verdict = v.verdict if v.verdict in ("agree", "differ") else "unknown"
        if verdict == "differ" and len({q["who"] for q in quotes}) < 2:
            verdict, quotes = "unknown", []  # розбіжність без двох дослівних цитат не показуємо
        out[v.topic_id] = {"verdict": verdict, "quotes": quotes, "note": v.note.strip() if verdict != "unknown" else "", "only_one": [q.model_dump() for q in v.only_one if true(q)]}
    return out


def order_topics(step: Step, views: dict[str, dict]) -> list[str]:
    ordinary = [t for t in step.topics if not t.decision]
    agree = [t.id for t in ordinary if views.get(t.id, {}).get("verdict") == "agree"]
    return agree + [t.id for t in ordinary if t.id not in agree] + [t.id for t in step.topics if t.decision]


def price(s: Session, project_id: int, n: int) -> float:
    """Скільки коштуватиме порівняти те, чого ще не порівнювали. Нуль, коли відповіді ті самі."""
    step, m = answers.step_of(s, project_id, n), last(s, project_id, n)
    shown = answers.visible(s, project_id, step, None)
    asked = _for_model(step, _todo(step, shown, m.views if m else {}), shown, len(participants(s, project_id)) < 2)
    return rough_price(sum(len(x["text"]) for xs in asked.values() for x in xs) + 2500, 1500) if asked else 0.0


def _order(step: Step, m: MeetingRow) -> list[str]:
    return [t for t in m.order if step.topic(t)] + [t.id for t in step.topics if t.id not in m.order]


def start(s: Session, project_id: int, n: int, topic_id: str = "", again: bool = False) -> MeetingRow:
    """Починає зустріч або відкриває завершену на потрібній темі. Порівнюємо лише те, що змінилося."""
    step = answers.step_of(s, project_id, n)
    m = last(s, project_id, n)
    reopened = m is not None and m.closed_at is not None
    if m is None:
        ready = [p for p in participants(s, project_id) if answers.may_see(s, project_id, step, p["user_id"])]
        if step.questions and not ready:
            raise ValueError("Спершу хоча б хтось має відповісти на запитання")
        publish(s, "MeetingStarting", {"project_id": project_id, "step": n})
    if m is None or reopened or again:
        shown, had = answers.visible(s, project_id, step, None), m.views if m else {}
        fresh = _compare(s, project_id, step, _todo(step, shown, had), shown)
        kept = {t: {"objections": had[t]["objections"]} for t in fresh if "objections" in had.get(t, {})}  # заперечення вже оплачено
        views = {**had, **{t: {**v, **kept.get(t, {})} for t, v in fresh.items()}}
        if m is None:
            m = MeetingRow(project_id=project_id, step=n, order=order_topics(step, views), position=0)
            s.add(m)
        m.views, m.closed_at = views, None
    order = _order(step, m)
    if topic_id in order:
        m.position = order.index(topic_id)
    elif reopened:
        done = {d.topic_id for d in decisions.current(s, project_id, n) if d.outcome != "later" and not d.stale}
        m.position = next((i for i, t in enumerate(order) if t not in done), m.position)
    s.commit()
    return m


def move(s: Session, project_id: int, n: int, position: int) -> None:
    m = last(s, project_id, n)
    if m is None or m.closed_at is not None:
        raise KeyError(n)
    m.position = min(max(0, position), len(_order(answers.step_of(s, project_id, n), m)) - 1)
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


def _seen(t: Topic, m: MeetingRow, shown: dict, debt: set[str]) -> dict | None:
    """Порівняння теми, доки воно стосується теперішніх відповідей. Закрив чи виправив — старі цитати зникають."""
    v = m.views.get(t.id)
    if v is None or debt & set(t.questions):
        return None
    if v.get("basis") and v["basis"] != _basis(t, shown):
        return {**EMPTY_VIEW, "changed": True, **({"objections": v["objections"]} if "objections" in v else {})}
    if v["verdict"] == "agree" and len(_speakers(t, shown)) == 1:
        v = {**v, "verdict": "one"}  # так записували давніші зустрічі
    return {k: x for k, x in v.items() if k != "basis"}


def _topic(s: Session, project_id: int, step: Step, t: Topic, m: MeetingRow, user_id: int, shown: dict, step_hints: list[dict]) -> dict:
    people = participants(s, project_id)
    decided = next((d for d in decisions.current(s, project_id, step.n) if d.topic_id == t.id), None)
    names = {p["user_id"]: p["name"] for p in people}
    debt = answers.owes(s, project_id, step, user_id) if user_id in names else set()
    known = facts.gather(s, project_id)
    out = {"id": t.id, "title": t.title, "ask": t.ask, "helper": t.helper, "many": t.many, "night": t.night,
           "ground": grounds.counted_for(t, known), "grounds": grounds.options(t, known), "on_guess": decisions.on_guess(s, project_id, t),
           "sheet": sheets.view(s, project_id, t.sheet) if t.sheet else None,
           "answers": [{"question": step.question(q).text, "question_id": q, "items": shown[q]} for q in t.questions if q in shown and q not in debt],
           "view": _seen(t, m, shown, debt), "hints": [h for h in step_hints if h["topic"] == t.id],
           "decision": decisions.out(decided, names) if decided else None, "point": t.decision, "options": [{"id": o.id, "text": o.t} for o in t.options],
           "archetypes": near_archetypes(step, t, shown) if t.helper == "archetypes" and not debt & set(t.questions) else []}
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
    enter(s, project_id, n, user_id)
    step = answers.step_of(s, project_id, n)
    shown = answers.visible(s, project_id, step, None)
    step_hints = hints.for_step(s, project_id, n)
    order = _order(step, m)
    at = min(m.position, len(order) - 1)
    done = {d.topic_id: d.outcome for d in decisions.current(s, project_id, n)}
    return {"step": n, "title": step.title, "position": at, "closed": m.closed_at is not None,
            "order": [{"id": t, "title": step.topic(t).title, "outcome": done.get(t)} for t in order],
            "topic": _topic(s, project_id, step, step.topic(order[at]), m, user_id, shown, step_hints),
            "deeper": answers.deeper_said(s, project_id, step), "price": price(s, project_id, n),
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
    if {p["user_id"] for p in participants(s, project_id)} - {a.user_id for a in decisions.opinions(s, project_id, n, topic_id)}:
        raise decisions.NotYet("Спершу кожен пише свою думку, потім шукаємо заперечення")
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
    m.views = {**m.views, t.id: {**(m.views.get(t.id) or EMPTY_VIEW), "objections": found}}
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
    return {"step": n, "title": step.title, "agreed": agreed, "check": check, "later": later, "after": step.after.model_dump(), "copy": "\n".join(text),
            "ordered": any((t := step.topic(d.topic_id)) and any(o.id == d.option and o.opens for o in t.options) and t.decision == 3 for d in rows)}
