"""Вміст кроку наперед: запитання, теми, робочі екрани, умова готовності. Видно ще до того, як до кроку дійшли."""
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, decisions, facts, sheets
from app.modules.journey.application.setup import is_host, project_steps
from app.modules.journey.domain import expr
from app.modules.journey.domain.template import Step


def of_step(s: Session, project_id: int, step: Step, user_id: int, known: dict, host: bool) -> dict:
    mine = {a.question_id: a for a in answers.rows_of(s, project_id, step.n, user_id)}
    made = {d.topic_id: d.outcome for d in decisions.current(s, project_id, step.n)}
    return {"parts": step.parts, "minutes": step.minutes,
            "questions": [{"id": q.id, "part": q.part, "text": q.text, "why": q.why, "host": q.host, "private": q.private, "can": host or not q.host,
                           "done": answers.filled(mine.get(q.id))} for q in step.questions],
            "deeper_list": [{"id": d.id, "text": d.text, "done": answers.filled(mine.get(d.id))} for d in step.deeper],
            "topics": [{"id": t.id, "title": t.title, "ask": t.ask, "point": bool(t.decision), "night": t.night, "options": [o.t for o in t.options],
                        "outcome": made.get(t.id)} for t in step.topics],
            "work": step.work,
            "sheets": [{"id": x.id, "title": x.title, "note": x.note, "fields": [f.label for f in x.fields], "filled": bool(sheets.get(s, project_id, x.id))} for x in step.sheets],
            "bring": [{"text": b.text, "ok": expr.true(b.when, known), "do": b.do, "how": b.how, "to": b.to} for b in step.bring],
            "after": step.after.model_dump()}


def whole_path(s: Session, project_id: int, user_id: int, menu: dict) -> dict:
    """Увесь шлях на одній сторінці. menu — стан кроків, той самий, що в меню."""
    known, host, steps = facts.gather(s, project_id, user_id), is_host(s, project_id, user_id), project_steps(s, project_id)
    return {**menu, "steps": [{**row, "heading": (x := steps[row["n"]]).heading, "goal": x.goal, **of_step(s, project_id, x, user_id, known, host),
                               "minimum": [{"text": m.text, "ok": expr.true(m.when, known)} for m in x.minimum]} for row in menu["steps"]]}
