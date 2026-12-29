"""На чому тримається рішення. «Люди сказали» і «порахували» дозволяє код, і лише тоді, коли такі дані є."""
from sqlalchemy.orm import Session

from app.modules.journey.application.facts import gather
from app.modules.journey.domain import expr
from app.modules.journey.domain.template import GROUNDS, Topic
from app.modules.journey.domain.wording import fill
from app.modules.journey.infrastructure.templates import ground_rules

ANY_PEOPLE = {"when": "people > 0", "say": "відповіли людей: {people}"}
EMPTY = {"people_said": "assumption", "calculated": "we_decided"}  # чим стає підстава, коли даних немає
REFUSED = {"people_said": "Від людей про це ще нічого немає. Поки що це ваше рішення або припущення", "calculated": "Числа для цієї теми ще не пораховано. Поки що це ваше рішення або припущення"}


def _rule(topic: Topic, ground: str) -> dict | None:
    if ground == topic.ground:
        return ground_rules().get(topic.slot) or (ANY_PEOPLE if ground == "people_said" else None)
    return ANY_PEOPLE if ground == "people_said" else None


def possible(topic: Topic, facts: dict) -> list[str]:
    """Що команда може поставити чесно. Своє рішення і припущення доступні завжди."""
    return ["we_decided", "assumption"] + [g for g in EMPTY if (r := _rule(topic, g)) and expr.true(r["when"], facts)]


def counted_for(topic: Topic, facts: dict) -> str:
    return topic.ground if topic.ground in possible(topic, facts) else EMPTY[topic.ground]


def options(topic: Topic, facts: dict) -> list[dict]:
    return [{"id": g, "label": GROUNDS[g]} for g in possible(topic, facts)]


def choose(s: Session, project_id: int, topic: Topic, outcome: str, wanted: str | None) -> dict:
    """Підстава і те, що за нею стоїть. Команда може змінити її, але не на дані, яких немає."""
    if wanted and wanted not in GROUNDS:
        raise ValueError("Невідома підстава")
    facts = gather(s, project_id)
    if wanted and wanted not in possible(topic, facts):
        raise ValueError(REFUSED[wanted])
    ground = wanted or ("assumption" if outcome == "check" else counted_for(topic, facts))
    rule = _rule(topic, ground) if ground in EMPTY else None
    return {"ground": ground, "refs": [{"kind": "data", "text": fill(rule["say"], facts)}] if rule else []}
