"""Те, що на зустрічі рахує код, а не модель."""
from app.modules.journey.application.meetings import near_archetypes
from app.modules.journey.domain.template import Option, Question, Step, Topic


def _step() -> tuple[Step, Topic]:
    q = Question(id="q", text="Яка він людина?", why="-", used_in="-", topic="t", kind="choice", multi=True,
                 options=[Option(t="жартує", a=["Блазень"]), Option(t="допомагає", a=["Опікун"]), Option(t="сперечається", a=["Бунтар", "Блазень"]), Option(t="мовчить")])
    t = Topic(id="t", title="Характер", ask="-", slot="character", ground="we_decided", questions=["q"], helper="archetypes")
    return Step.model_construct(questions=[q], topics=[t], archetypes={"Блазень": "з ним легко"}), t


def test_archetypes_come_with_the_choices_that_led_there():
    step, topic = _step()
    got = near_archetypes(step, topic, {"q": [{"who": "Перша", "value": ["жартує", "сперечається"]}, {"who": "Друга", "value": ["жартує", "мовчить"]}]})
    assert [x["name"] for x in got] == ["Блазень", "Бунтар"]  # той, на кого натякнуло більше виборів, перший
    assert got[0]["about"] == "з ним легко"
    assert got[0]["because"][0] == {"text": "жартує", "who": ["Перша", "Друга"]}


def test_no_answers_no_archetypes():
    step, topic = _step()
    assert near_archetypes(step, topic, {}) == []
