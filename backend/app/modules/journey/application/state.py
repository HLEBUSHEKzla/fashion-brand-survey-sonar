"""Де команда зараз. Стан рахується з даних, руками його ніхто не ставить."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, decisions, facts, hints, meetings, sheets
from app.modules.journey.application.setup import is_host, participants, project_steps
from app.modules.journey.domain import expr
from app.modules.journey.domain.template import Step
from app.modules.journey.infrastructure.models import AnswerRow, ForecastRow

WORDS = {"not_prepared": "ще не готувались", "data": "чекаємо на дані", "waiting": "чекаємо на відповіді", "ready": "можна зустрічатися", "meeting": "зустріч триває",
         "after": "зустріч була, дечого бракує", "done": "готово", "review": "варто переглянути"}
OPENING = 8  # після рішення про партію відкриваються кроки 9–11


def missing(step: Step, known: dict) -> list[str]:
    return [m.text for m in step.minimum if not expr.true(m.when, known)]


def step_state(s: Session, project_id: int, step: Step, known: dict, user_id: int) -> str:
    if any(d.stale for d in decisions.current(s, project_id, step.n)):
        return "review"
    m = meetings.last(s, project_id, step.n)
    lack = missing(step, known)
    if m and m.closed_at is None:
        return "meeting"
    if not lack and (m or (step.already and expr.true(step.already, known))):
        return "done"
    if m:
        return "after"
    if step.already and expr.true(step.already, known):
        return "done"  # проєкт почали до появи шляху: зроблене не питаємо вдруге
    people = {p["user_id"] for p in participants(s, project_id)}
    if user_id in people and not answers.has_sent(s, project_id, step, user_id):
        return "not_prepared"
    if any(not expr.true(b.when, known) for b in step.bring):
        return "data"
    return "waiting" if answers.waiting(s, project_id, step) else "ready"


def _active(s: Session, project_id: int, steps: dict[int, Step], states: dict[int, str]) -> int:
    """Поточний крок: останній, де щось робили. Якщо він готовий, то наступний після нього."""
    touched = set(s.scalars(select(AnswerRow.step).where(AnswerRow.project_id == project_id, AnswerRow.sent.is_(True))))
    touched |= {n for n in steps if meetings.last(s, project_id, n)} | {n for n, x in states.items() if x == "done"}
    n = max(touched, default=min(steps))
    while states.get(n) == "done" and n + 1 in steps:
        n += 1
    return n


def overview(s: Session, project_id: int, user_id: int, known: dict | None = None) -> dict:
    steps = project_steps(s, project_id)
    known = facts.gather(s, project_id, user_id) if known is None else known
    states = {n: step_state(s, project_id, x, known, user_id) for n, x in steps.items()}
    opened = bool(known.get("batch_confirmed"))
    shown = {n: x for n, x in steps.items() if n <= OPENING or opened}
    current = min(_active(s, project_id, shown, states), max(shown))
    return {"current": current, "opened": opened, "host": is_host(s, project_id, user_id),
            "participant": user_id in {p["user_id"] for p in participants(s, project_id)},
            "people": [{"name": p["name"], "label": p["label"], "me": p["user_id"] == user_id} for p in participants(s, project_id)],
            "steps": [{"n": n, "key": x.key, "title": x.title, "state": states[n], "state_words": WORDS[states[n]],
                       "current": n == current, "future": n > current and states[n] == "not_prepared"} for n, x in shown.items()]}


def _now(s: Session, project_id: int, step: Step, state: str, known: dict, user_id: int) -> dict:
    """Одна головна дія екрана."""
    wait = [p["name"] for p in answers.waiting(s, project_id, step)]
    if state == "not_prepared":
        mine = answers.rows_of(s, project_id, step.n, user_id)
        begun = sum(answers.filled(a) for a in mine if step.question(a.question_id))
        return {"title": f"Підготуватися: {step.minutes} хвилин", "text": f"Відповіді на {begun} вже збережено. Можна продовжити з того самого місця." if begun
                else "Кожен відповідає сам. Чужих відповідей не видно, доки не надіслано власну.", "button": "Продовжити" if begun else "Почати", "to": "prepare"}
    if state == "data":
        need = next(b for b in step.bring if not expr.true(b.when, known))
        return {"title": need.do, "text": need.how, "button": "Додати, що дізналися", "to": need.to}
    if state == "waiting":
        return {"title": "Чекаємо на " + ", ".join(wait), "text": "Відповіді відкриються всім, коли людина надішле свою.", "button": None, "to": None}
    if state == "ready":
        return {"title": "Можна зустрічатися", "text": f"Тем {len(step.topics)}, по одній на екран. Спершу те, де ви згодні.", "button": "Розпочати зустріч", "to": "meeting"}
    if state == "meeting":
        return {"title": "Зустріч триває", "text": "Продовжуйте з теми, на якій зупинились.", "button": "Повернутися до зустрічі", "to": "meeting"}
    if state == "after":
        lack = next(m for m in step.minimum if not expr.true(m.when, known))
        return {"title": f"Бракує: {lack.text}", "text": "Це найменше, без чого наступний крок стоятиме на здогадах.", "button": "Повернутися до зустрічі", "to": "meeting"}
    if state == "review":
        return {"title": "Дещо змінилося", "text": "Рішення нижче спиралися на те, що тепер інакше. Гляньте, чи вони ще ваші.", "button": None, "to": "review"}
    after = project_steps(s, project_id).get(step.n + 1)
    return {"title": "Крок готовий", "text": step.after.out, "button": f"Далі: {after.title}" if after else None, "to": f"step:{step.n + 1}" if after else None}


def step_view(s: Session, project_id: int, n: int, user_id: int) -> dict:
    steps = project_steps(s, project_id)
    if n not in steps:
        raise KeyError(n)
    step, known = steps[n], facts.gather(s, project_id, user_id)
    state = step_state(s, project_id, step, known, user_id)
    m = meetings.last(s, project_id, n)
    rows = decisions.current(s, project_id, n)
    names = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    titles = {t.id: t.title for t in step.topics}
    differ = [titles[t] for t, v in (m.views if m else {}).items() if v.get("verdict") == "differ" and t in titles][:3]
    previous = steps.get(n - 1)
    results_open = n != 2 or forecast_made(s, project_id, user_id)
    return {"n": n, "key": step.key, "title": step.title, "heading": step.heading, "goal": step.goal, "lesson": step.lesson, "glossary": step.glossary,
            "state": state, "state_words": WORDS[state], "now": _now(s, project_id, step, state, known, user_id),
            "questions_count": sum(q.part == 1 and not q.host for q in step.questions), "minutes": step.minutes,
            "hints": hints.for_step(s, project_id, n, user_id, known), "dismissed": hints.dismissed(s, project_id, n), "model": hints.model_state(s, project_id, n),
            "minimum": [{"text": x.text, "ok": expr.true(x.when, known)} for x in step.minimum],
            "bring": [{"text": b.text, "ok": expr.true(b.when, known), "do": b.do, "how": b.how, "to": b.to} for b in step.bring],
            "people": [{"name": p["name"], "sent": answers.has_sent(s, project_id, step, p["user_id"])} for p in participants(s, project_id)],
            "me": {"participant": user_id in names, "host": is_host(s, project_id, user_id), "sent": answers.has_sent(s, project_id, step, user_id)},
            "meeting": {"open": m.closed_at is None, "at": m.started_at.isoformat()} if m else None, "meeting_price": meetings.price(s, project_id, n),
            "differ": differ, "decisions": [{**decisions.out(d, names), "title": titles.get(d.topic_id, "")} for d in rows],
            "returns": decisions.returns(s, project_id, n), "open_questions": answers.open_questions(s, project_id, n),
            "after": step.after.model_dump(), "before": previous.after.model_dump() if previous else None,
            "topics": [{"id": t.id, "title": t.title, "point": bool(t.decision)} for t in step.topics],
            "work": step.work, "sheets": [{"id": x.id, "title": x.title, "filled": bool(sheets.get(s, project_id, x.id))} for x in step.sheets],
            "deeper": len(step.deeper), "results_open": results_open,
            "extra": {"funding": step.funding, "maker_questions": step.maker_questions, "sensitive_check": step.sensitive_check},
            "next": {"n": n + 1, "title": steps[n + 1].title, "heading": steps[n + 1].heading} if n + 1 in steps and (n < OPENING or known.get("batch_confirmed")) else None}


def forecast_made(s: Session, project_id: int, user_id: int) -> bool:
    """Результати опитування відкриваються після власного прогнозу. Хто не засновник, той прогнозу не дає."""
    people = {p["user_id"] for p in participants(s, project_id)}
    if user_id not in people:
        return True
    step = project_steps(s, project_id)[2]
    qid = next(q.id for q in step.questions if q.kind == "forecast")
    known = s.scalar(select(ForecastRow.id).where(ForecastRow.project_id == project_id, ForecastRow.step == 2, ForecastRow.user_id == user_id).limit(1))
    return bool(known) or any(a.question_id == qid and a.sent for a in answers.rows_of(s, project_id, 2, user_id))
