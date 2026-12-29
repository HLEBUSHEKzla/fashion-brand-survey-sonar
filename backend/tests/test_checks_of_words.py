"""Лазівки, через які слабкі слова могли б виглядати доведеними."""
import pytest

from app.modules.ingestion.api import import_file
from app.modules.prioritization.api import (
    add_behavior_test,
    answer_checks,
    behavior_tests,
    finish_behavior_test,
    own_and_strangers,
    resettle,
    review_signal,
    signal_rows,
)
from app.modules.prioritization.infrastructure.models import SignalRow
from app.modules.projects.api import create_project
from app.modules.research.api import search
from app.modules.research.domain.query import leaks
from app.modules.survey_plan.api import get_plan, question_index, save_plan, set_question_version
from app.shared.db import SessionLocal
from tests.test_words import PLAN, _forms, survey  # noqa: F401 — фікстура з анкетами


def _claim(s, pid, claim, people, kind="future", words=3):
    s.add(SignalRow(project_id=pid, key="S1", theme_key="T1", title="Т", claim=claim, level=2, level_label="сигнал", reasons=[], n_respondents=len(people),
                    claim_kind=kind, extra={"words_level": words, "people": people}))
    s.commit()
    resettle(s, pid)
    return signal_rows(s, pid)[0]


def test_one_buyer_of_one_proves_nothing(survey):  # noqa: F811
    s, pid = survey
    x = _claim(s, pid, "Куплять яскраву сумку", ["W20", "W21", "W22"])
    with pytest.raises(ValueError, match="сподіваєтесь"):
        add_behavior_test(s, pid, x.claim, 6, "Передзамовлення", p0=0.02, planned=1)
    t = add_behavior_test(s, pid, x.claim, 6, "Передзамовлення", p0=0.02, p1=0.04, planned=1)
    assert t["planned"] == 391
    assert finish_behavior_test(s, pid, t["id"], seen=1, did=1)["outcome"] == "few" and signal_rows(s, pid)[0].level == 2


def test_corrected_result_leaves_a_trace(survey):  # noqa: F811
    s, pid = survey
    x = _claim(s, pid, "Куплять яскраву сумку", ["W20", "W21", "W22"])
    t = add_behavior_test(s, pid, x.claim, 6, "Передзамовлення", p0=0.02, p1=0.04)
    finish_behavior_test(s, pid, t["id"], seen=400, did=2)
    again = finish_behavior_test(s, pid, t["id"], seen=400, did=24, note="Порахували оплати з другого каналу")
    assert again["outcome"] == "passed" and "Було записано 2 з 400 (не пройдено)" in again["note"] and "другого каналу" in again["note"]


def test_buying_does_not_explain_why(survey):  # noqa: F811
    s, pid = survey
    x = _claim(s, pid, "Обирають через колір", ["W20", "W21", "W22"], kind="cause")
    paid = add_behavior_test(s, pid, x.claim, 6, "Продали 24", p0=0.02, p1=0.04)
    finish_behavior_test(s, pid, paid["id"], seen=400, did=24)
    assert signal_rows(s, pid)[0].level == 2
    one = add_behavior_test(s, pid, x.claim, 4, "Дві сумки, різниця лише в кольорі", p0=0.5, p1=0.7, one_detail=True)
    finish_behavior_test(s, pid, one["id"], seen=200, did=150)
    assert signal_rows(s, pid)[0].level == 3


def test_failure_cannot_be_reworded_away(survey):  # noqa: F811
    s, pid = survey
    x = _claim(s, pid, "Куплять яскраву сумку", ["W20", "W21", "W22"])
    t = add_behavior_test(s, pid, x.claim, 6, "Передзамовлення", p0=0.02, p1=0.04)
    finish_behavior_test(s, pid, t["id"], seen=400, did=2)
    review_signal(s, pid, x.id, "changed", "точніше слово", None, "Яскраву сумку придбають", "Ведучий", "2026-01-01")
    assert behavior_tests(s, pid)[0]["claim"] == "Яскраву сумку придбають"
    resettle(s, pid)
    assert signal_rows(s, pid)[0].level == 1


def test_unmarked_person_is_not_a_stranger(survey):  # noqa: F811
    s, pid = survey
    x = _claim(s, pid, "Куплять яскраву сумку", ["W01", "W02", "Z99"], kind="experience")
    assert x.extra["audience"] == {"own": 2, "strangers": 0, "unknown": 1} and x.extra["own_only"] and x.level == 2


def test_own_people_and_strangers_side_by_side(survey):  # noqa: F811
    s, pid = survey
    r = own_and_strangers(s, pid)
    assert (r["own"], r["strangers"], r["unknown"]) == (10, 29, 0) and r["tested"] > 0
    assert not any(x["q"] == "Q6" for x in r["found"])  # «чи знали нас» ділить групи за означенням, це не знахідка
    assert r["needed"]["big"] < r["needed"]["small"]


def test_too_early_to_count():
    with SessionLocal() as s:
        pid = create_project(s, "Рано").id
        save_plan(s, pid, PLAN)
        import_file(s, pid, "forms.csv", _forms(4), question_index(PLAN))
        r = answer_checks(s, pid)
        assert r["intent"] is None and not r["versions"]
        assert any("справжні" in n and "4" in n for n in r["early"]) and any("Дві версії" in n for n in r["early"])


def test_second_wording(survey):  # noqa: F811
    s, pid = survey
    set_question_version(s, pid, "Q2", "Яка сума для вас нормальна?")
    assert next(q for q in get_plan(s, pid)["questions"] if q["id"] == "Q2")["text_b"]
    set_question_version(s, pid, "Q2", "")
    assert "text_b" not in next(q for q in get_plan(s, pid)["questions"] if q["id"] == "Q2")
    with pytest.raises(ValueError):
        set_question_version(s, pid, "Q2", "скільки готові віддати?")
    with pytest.raises(ValueError):
        set_question_version(s, pid, "Q4", "Чи певні ви?")
    with pytest.raises(KeyError):
        set_question_version(s, pid, "Q99", "Що?")


@pytest.mark.parametrize("query", ["відгуки про Мряку", "сумки мряки ціни", "Mriaka bags", "чому люблять бренд «Мряка»"])
def test_brand_name_is_caught_in_any_form(query):
    assert "назва або ім'я" in leaks(query, ["Мряка"], [])


def test_ordinary_words_are_not_names():
    assert leaks("durability willingness to pay clothing", ["Мряка", "Олена Гай"], []) == []
    assert leaks("дослідження покупок одягу 2024", ["Мряка"], [], numbers=False) == []


def test_web_search_keeps_the_brand_inside(survey, client, project, analyst):  # noqa: F811
    s, pid = survey
    with pytest.raises(ValueError, match="не піде назовні"):
        search(s, pid, "що кажуть про бренд Слова")
    name = client.get(f"/api/projects/{project['id']}", headers=analyst).json()["name"]
    assert client.post(f"/api/projects/{project['id']}/research", headers=analyst, json={"query": f"відгуки про {name}"}).status_code == 409
