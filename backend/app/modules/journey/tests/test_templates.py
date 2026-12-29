"""Шаблони кроків: кожна вказівка з'являється, коли має, і мовчить, коли не має."""
import re

import pytest

from app.modules.journey.application import hints
from app.modules.journey.domain import expr, wording
from app.modules.journey.domain.template import Step
from app.modules.journey.infrastructure.templates import all_packs, base_steps, category_pack, sensitive_day, steps_with

STEPS = steps_with(tuple(all_packs()))
RULES = [h for x in STEPS.values() for h in x.hints if h.when]


@pytest.mark.parametrize("h", RULES, ids=lambda h: h.id)
def test_hint_appears_when_it_should(h):
    assert h.shows is not None, "немає прикладу, коли вказівка має з'явитися"
    assert expr.true(h.when, h.shows)
    text = wording.fill(h.text, h.shows)
    assert "{" not in text and "None" not in text


@pytest.mark.parametrize("h", [h for h in RULES if h.when != "True"], ids=lambda h: h.id)
def test_hint_stays_silent_when_it_should(h):
    assert h.hides is not None, "немає прикладу, коли вказівка має мовчати"
    assert not expr.true(h.when, h.hides)
    assert not expr.true(h.when, {}) or "not " in h.when, "без жодних даних вказівки бути не може"


@pytest.mark.parametrize("h", [h for x in STEPS.values() for h in x.hints], ids=lambda h: h.id)
def test_hint_explains_itself(h):
    assert h.why and h.source and h.do and h.to and 1 <= h.cost <= 10
    assert h.level != "stop" or h.by in ("code", "pack"), "зупиняти команду може лише код"
    assert h.check or h.when


def test_every_step_is_complete():
    assert [x.n for x in base_steps()] == list(range(1, 12))
    for x in base_steps():
        assert x.minimum and x.topics and x.deeper and x.lesson and x.after.out
        asked = {q for t in x.topics for q in t.questions}
        assert asked == {q.id for q in x.questions}, "кожне запитання має потрапити в тему зустрічі"
        for q in x.questions:
            assert q.why and q.used_in
            assert q.kind not in ("text", "list") or q.host or q.private or (q.weak and q.strong), f"{q.id}: немає слабкого й сильного прикладу"


def test_decision_points_are_where_the_course_puts_them():
    assert {t.decision: x.n for x in base_steps() for t in x.topics if t.decision} == {1: 2, 2: 5, 3: 8}


def test_topics_lean_only_on_known_things():
    gives = {t.gives for x in base_steps() for t in x.topics if t.gives}
    assert {k for x in base_steps() for t in x.topics for k in t.needs} <= gives


def test_new_question_needs_no_code():
    raw = base_steps()[0].model_dump()
    raw["questions"].append({"id": "q1.x", "text": "Нове?", "why": "Перевірка", "used_in": "тест", "topic": "t1.1", "part": 2, "kind": "number"})
    assert Step.model_validate(raw).question("q1.x")


def test_expression_language_is_closed():
    for bad in ("__import__('os')", "a.b", "[1]", "x if y else z", "len(a)", "lambda: 1"):
        with pytest.raises((ValueError, SyntaxError)):
            expr.parse(bad)
    assert not expr.true("a < 5", {"a": None}) and expr.true("a is None", {}) and not expr.true("a / b > 1", {"a": 1, "b": 0})


def test_numbers_are_written_the_ukrainian_way():
    assert wording.fill("{a:%} і {b:.2f}, {c} грн", {"a": 0.474, "b": 3.0, "c": 125000}) == "47% і 3,00, 125\u00a0000 грн"
    assert wording.number(-4500) == "−4\u00a0500" and wording.number(1.5) == "1,5"
    assert [wording.plural(n, "людина", "людини", "людей") for n in (1, 3, 5, 11, 21, 112)] == ["людина", "людини", "людей", "людей", "людина", "людей"]


def test_categories_find_their_packs():
    assert category_pack("Панчішні вироби") == "underwear" and category_pack("шкіряні сумки") == "shoes_bags" and category_pack("свічки") is None
    assert "underwear" not in {h.id for h in steps_with(())[9].hints}
    assert "В9.5" in {h.id for h in steps_with(("underwear",))[9].hints} and "В9.5" not in {h.id for h in steps_with(())[9].hints}


def test_memorial_days():
    from datetime import date

    assert "24 лютого" in sensitive_day(date(2027, 2, 24)) and sensitive_day(date(2027, 3, 24)) is None
    assert "голодомор" in sensitive_day(date(2026, 11, 28)) and sensitive_day(date(2026, 11, 21)) is None


def test_no_foreign_category_in_common_steps():
    """Спільні кроки не знають, що саме робить бренд."""
    text = " ".join(str(x.model_dump()) for x in base_steps()).lower()
    assert not re.search(r"колгот|панч[оі]|білизн", text)


def test_used_facts_cover_text_and_condition():
    h = next(h for h in RULES if h.id == "В5.5")
    assert set(hints.used_facts(h, {"slow_deepest": -1})) == {"slow_deepest", "slow_negative_month", "slow_gap"}
