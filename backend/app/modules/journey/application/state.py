"""Де команда зараз. Стан рахується з даних, руками його ніхто не ставить."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, contents, decisions, facts, hints, meetings
from app.modules.journey.application.setup import is_host, participants, project_steps
from app.modules.journey.domain import expr
from app.modules.journey.domain.template import Step
from app.modules.journey.domain.wording import counted
from app.modules.journey.infrastructure.models import AnswerRow, ForecastRow
from app.modules.projects.api import get_context

WORDS = {"not_prepared": "ще не готувались", "data": "чекаємо на дані", "waiting": "чекаємо на відповіді", "ready": "можна зустрічатися", "meeting": "зустріч триває", "more": "є нове запитання",
         "after": "зустріч була, дечого бракує", "done": "готово", "review": "варто переглянути"}
OPENING = 8  # кроки 9–11 видно завжди, а черга до них доходить після рішення про партію


def missing(step: Step, known: dict, owed: list[dict]) -> list[dict]:
    """Чого бракує кроку: мінімум із шаблону і запитання, на які досі «не знаю», хоча тут без відповіді вже важко."""
    return [{"text": m.text, "to": m.to, "do": m.do} for m in step.minimum if not expr.true(m.when, known)] + [_owed(x) for x in owed if x["needed_at"] == step.n]


def _owed(x: dict) -> dict:
    to = f"step:{x['step']}/prepare?q={x['question_id']}" if x["mine"] else f"topic:{x['topic_id']}"
    return {"text": f"відповідь на «{x['text']}»", "to": to, "do": "Відповісти" if x["mine"] else "Обговорити", "owed": True}


def step_state(s: Session, project_id: int, step: Step, known: dict, user_id: int, owed: list[dict]) -> str:
    if any(d.stale for d in decisions.current(s, project_id, step.n)):
        return "review"
    m = meetings.last(s, project_id, step.n)
    if m and m.closed_at is None:
        return "meeting"
    earlier = bool(step.already) and expr.true(step.already, known)  # проєкт почали до появи шляху: зроблене не питаємо вдруге
    night = decisions.after_night(s, project_id, step)
    if not missing(step, known, owed) and (m or earlier) and not (night and night[0] == "ask"):
        return "done"
    if m:
        return "after"
    if earlier:
        return "done"
    people = {p["user_id"] for p in participants(s, project_id)}
    if user_id in people and not answers.has_sent(s, project_id, step, user_id):
        return "more" if answers.may_see(s, project_id, step, user_id) else "not_prepared"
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
    owed = answers.open_questions(s, project_id, viewer_id=user_id)
    states = {n: step_state(s, project_id, x, known, user_id, owed) for n, x in steps.items()}
    opened = bool(known.get("batch_confirmed"))
    ready = {n: x for n, x in steps.items() if n <= OPENING or opened}
    current = min(_active(s, project_id, ready, states), max(ready))
    return {"current": current, "opened": opened, "host": is_host(s, project_id, user_id),
            "participant": user_id in {p["user_id"] for p in participants(s, project_id)},
            "people": [{"name": p["name"], "label": p["label"], "me": p["user_id"] == user_id} for p in participants(s, project_id)],
            "steps": [{"n": n, "key": x.key, "title": x.title, "state": states[n], "state_words": WORDS[states[n]],
                       "current": n == current, "future": n > current and states[n] == "not_prepared", "later": n not in ready} for n, x in steps.items()]}


def whole_path(s: Session, project_id: int, user_id: int) -> dict:
    return contents.whole_path(s, project_id, user_id, overview(s, project_id, user_id))


def _now(s: Session, project_id: int, step: Step, state: str, known: dict, user_id: int, owed: list[dict]) -> dict:
    """Одна головна дія екрана."""
    wait = [p["name"] for p in answers.waiting(s, project_id, step)]
    if state == "not_prepared":
        mine = answers.rows_of(s, project_id, step.n, user_id)
        begun = sum(answers.filled(a) for a in mine if step.question(a.question_id))
        return {"title": f"Підготуватися: {step.minutes} хвилин", "text": f"Відповіді на {begun} вже збережено. Можна продовжити з того самого місця." if begun
                else "Кожен відповідає сам. Чужих відповідей не видно, доки не надіслано власну.", "button": "Продовжити" if begun else "Почати", "to": "prepare"}
    if state == "more":
        count = len(answers.owes(s, project_id, step, user_id))
        return {"title": f"З'явилося {counted(count, 'нове запитання', 'нові запитання', 'нових запитань')}", "text": "Його додано до кроку вже після твоїх відповідей. Решту писати заново не треба.",
                "button": "Відповісти", "to": "prepare"}
    if state == "data":
        need = next(b for b in step.bring if not expr.true(b.when, known))
        return {"title": need.do, "text": need.how, "button": "Додати, що дізналися", "to": need.to}
    if state == "waiting":
        return {"title": "Чекаємо на " + ", ".join(wait), "text": "Відповіді відкриються всім, коли людина надішле свою.", "button": None, "to": None}
    if state == "ready":
        return {"title": "Можна зустрічатися", "text": f"Тем {len(step.topics)}, по одній на екран. Спершу те, де ви згодні.", "button": "Розпочати зустріч", "to": "meeting"}
    joins = user_id in {p["user_id"] for p in participants(s, project_id)}
    if state == "meeting" and joins and not answers.may_see(s, project_id, step, user_id):
        return {"title": "Зустріч уже почалася", "text": "Спершу надішли свої відповіді. Тоді відкриються й чужі.", "button": "Відповісти", "to": "prepare"}
    if state == "meeting":
        return {"title": "Зустріч триває", "text": "Продовжуйте з теми, на якій зупинились.", "button": "Повернутися до зустрічі", "to": "meeting"}
    if state == "after":
        night = decisions.after_night(s, project_id, step)
        if night and night[0] == "ask":
            d = night[1]
            return {"title": "Досі подобається?", "text": d.statement, "button": "Так, лишаємо", "to": f"still:{d.id}", "other": {"text": "Ні, обговоримо ще раз", "to": f"topic:{d.topic_id}"}}
        lack = missing(step, known, owed)
        first = lack[0]
        if night and "ніч" in first["text"]:
            return {"title": "Відкладіть до завтра", "text": "Завтра Сонар спитає одне: «Досі подобається?»", "button": None, "to": None}
        if first.get("owed"):
            return {"title": "Лишилося одне «Не знаю»", "text": f"Потрібна {first['text']}. На цьому кроці без неї вже важко.", "button": first["do"], "to": first["to"]}
        return {"title": f"Бракує: {first['text']}", "text": "Це найменше, без чого наступний крок стоятиме на здогадах.", "button": first["do"] or "Повернутися до зустрічі", "to": first["to"] or "meeting"}
    if state == "review":
        return {"title": "Дещо змінилося", "text": "Рішення нижче спиралися на те, що тепер інакше. Гляньте, чи вони ще ваші.", "button": None, "to": "review"}
    after = project_steps(s, project_id).get(step.n + 1)
    return {"title": "Крок готовий", "text": step.after.out, "button": f"Далі: {after.title}" if after else None, "to": f"step:{step.n + 1}" if after else None}


def _ahead(step: Step, menu: dict) -> dict | None:
    """До кроку ще не дійшли: головне зараз в іншому місці. Почати тут теж можна, це не замок."""
    rows = {x["n"]: x for x in menu["steps"]}
    now = rows[menu["current"]]
    if not rows[step.n]["future"]:
        return None
    return {"title": "Сюди ви дійдете після рішення про партію" if rows[step.n]["later"] else "До цього кроку ще дійдете",
            "text": f"Зараз ви на кроці {now['n']}, «{now['title']}». А тут уже видно все, що буде.", "button": f"До кроку «{now['title']}»", "to": f"step:{now['n']}", "ahead": True,
            "other": {"text": "Почати цей крок уже зараз", "to": "prepare"}}


def step_view(s: Session, project_id: int, n: int, user_id: int) -> dict:
    steps = project_steps(s, project_id)
    if n not in steps:
        raise KeyError(n)
    step, known = steps[n], facts.gather(s, project_id, user_id)
    owed = answers.open_questions(s, project_id, n, user_id)
    state = step_state(s, project_id, step, known, user_id, owed)
    sees = answers.may_see(s, project_id, step, user_id)
    m = meetings.last(s, project_id, n)
    rows = decisions.current(s, project_id, n)
    names = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    titles = {t.id: t.title for t in step.topics}
    differ = [titles[t] for t, v in (m.views if m and sees else {}).items() if v.get("verdict") == "differ" and t in titles][:3]
    previous = steps.get(n - 1)
    results_open = n != 2 or forecast_made(s, project_id, user_id)
    now = _now(s, project_id, step, state, known, user_id, owed)
    if state == "not_prepared" and now["button"] == "Почати":
        now = _ahead(step, overview(s, project_id, user_id, known)) or now
    return {"n": n, "key": step.key, "title": step.title, "heading": step.heading, "goal": step.goal, "lesson": step.lesson, "glossary": step.glossary,
            "state": state, "state_words": WORDS[state], "now": now,
            **contents.of_step(s, project_id, step, user_id, known, is_host(s, project_id, user_id)),
            "hints": hints.for_step(s, project_id, n, user_id, known), "dismissed": hints.dismissed(s, project_id, n, user_id), "model": hints.model_state(s, project_id, n),
            "minimum": [{"text": x.text, "ok": expr.true(x.when, known)} for x in step.minimum] + [{"text": _owed(x)["text"], "ok": False} for x in owed if x["needed_at"] == n],
            "people": [{"name": p["name"], "sent": answers.has_sent(s, project_id, step, p["user_id"])} for p in participants(s, project_id)],
            "me": {"participant": user_id in names, "host": is_host(s, project_id, user_id), "sent": answers.has_sent(s, project_id, step, user_id)},
            "meeting": {"open": m.closed_at is None, "at": m.started_at.isoformat()} if m else None, "meeting_price": meetings.price(s, project_id, n),
            "differ": differ, "decisions": [{**decisions.out(d, names), "title": titles.get(d.topic_id, "")} for d in rows],
            "returns": decisions.returns(s, project_id, n), "open_questions": owed,
            "before": previous.after.model_dump() if previous else None,
            "deeper": len(step.deeper), "had": _had(s, project_id, n, rows), "results_open": results_open,
            "extra": {"funding": step.funding, "maker_questions": step.maker_questions, "sensitive_check": step.sensitive_check},
            "next": {"n": n + 1, "title": steps[n + 1].title, "heading": steps[n + 1].heading} if n + 1 in steps else None}


def _had(s: Session, project_id: int, n: int, made: list) -> list[dict]:
    """Записане до появи шляху. Це матеріал для першої зустрічі, а не готове рішення."""
    if n != 1 or any(d.slot == "idea" and d.outcome == "agreed" for d in made):
        return []
    c = get_context(s, project_id)
    return [{"title": t, "text": x.strip()} for t, x in (("Про бренд", c.brand_dna), ("Що хотіли дізнатися", c.research_goals)) if x.strip()]


def forecast_made(s: Session, project_id: int, user_id: int) -> bool:
    """Результати опитування відкриваються після власного прогнозу. Хто не засновник, той прогнозу не дає."""
    people = {p["user_id"] for p in participants(s, project_id)}
    if user_id not in people:
        return True
    step = project_steps(s, project_id)[2]
    qid = next(q.id for q in step.questions if q.kind == "forecast")
    known = s.scalar(select(ForecastRow.id).where(ForecastRow.project_id == project_id, ForecastRow.step == 2, ForecastRow.user_id == user_id).limit(1))
    return bool(known) or any(a.question_id == qid and a.sent and a.value for a in answers.rows_of(s, project_id, 2, user_id))
