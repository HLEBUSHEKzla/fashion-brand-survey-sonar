"""Перевірка слів на даних: свої й незнайомі, впевненість, дві версії запитання, зв'язки зі стилем, вчинки з порогом."""
import csv
import io

import pytest

from app.modules.ingestion.api import groups, import_file
from app.modules.prioritization.api import add_behavior_test, answer_checks, behavior_tests, drop_behavior_test, finish_behavior_test, links, resettle, set_kind, signal_rows, signals
from app.modules.prioritization.infrastructure.models import SignalRow
from app.modules.projects.api import create_project
from app.modules.survey_plan.api import question_index, save_plan
from app.shared.db import SessionLocal

PLAN = {"goals": [], "hypotheses": [], "questions": [
    {"id": "Q1", "text": "Як ви зазвичай одягаєтеся?", "type": "multi", "options": ["базово", "яскраво"], "method": "style"},
    {"id": "Q2", "text": "Скільки готові віддати?", "type": "single", "options": ["до 1000", "понад 1000"]},
    {"id": "Q3", "text": "Чи купите?", "type": "single", "options": ["так", "ні"], "method": "intent", "text_b": "Чи замовите просто зараз?"},
    {"id": "Q4", "text": "Наскільки впевнені, від 0 до 10?", "type": "likert", "scale": {"min": 0, "max": 10}, "method": "certainty", "of": "Q3"},
    {"id": "Q5", "text": "Коли купували востаннє?", "type": "single", "options": ["цього місяця", "понад пів року тому"], "method": "bought"},
    {"id": "Q6", "text": "Чи знали про нас?", "type": "single", "options": ["ні, вперше чую", "так, знаю вас"], "method": "knows_brand"},
    {"id": "Q7", "text": "Кава чи чай?", "type": "single", "options": ["кава", "чай"]},
]}


def _forms(n=40):
    out = io.StringIO()
    w = csv.DictWriter(out, ["respondent_id", "age_group", "seconds", "Q1", "Q2", "Q3", "Q3_version", "Q4", "Q5", "Q6", "Q7"])
    w.writeheader()
    for i in range(n):
        bright = i % 2 == 0
        w.writerow({"respondent_id": f"W{i:02d}", "age_group": "до 18" if i == 39 else "25–34", "seconds": 200, "Q1": "яскраво" if bright else "базово",
                    "Q2": "понад 1000" if bright and i % 10 else "до 1000", "Q3": "так" if i % 4 != 3 else "ні", "Q3_version": "A" if i < 20 else "B",
                    "Q4": 9 if i % 4 == 0 else 5, "Q5": "цього місяця" if i % 3 else "понад пів року тому",
                    "Q6": "так, знаю вас" if i < 10 else "ні, вперше чую", "Q7": "кава" if i % 3 == 1 else "чай"})
    return out.getvalue().encode()


@pytest.fixture()
def survey():
    with SessionLocal() as s:
        pid = create_project(s, "Слова", category="сумки").id
        save_plan(s, pid, PLAN)
        import_file(s, pid, "forms.csv", _forms(), question_index(PLAN))
        yield s, pid


def test_people_know_the_brand_or_not(survey):
    s, pid = survey
    g = groups(s, pid)
    assert (g["people"], g["own"], g["strangers"], g["minors"]) == (39, 10, 29, 1)
    assert g["minors_share"] == pytest.approx(1 / 40)


def test_style_is_linked_with_price_and_noise_is_not(survey):
    s, pid = survey
    r = links(s, pid)
    first = r["links"][0]
    assert first["style"] and first["a"]["option"] in ("базово", "яскраво") and first["b"]["q"] == "Q2"
    assert first["k"] / first["n"] - first["rest_k"] / first["rest_n"] == pytest.approx(first["gap"])
    assert r["tested"] > len(r["links"]) and not any("Q7" in (x["a"]["q"], x["b"]["q"]) and x["style"] for x in r["links"])
    assert any("збіг" in m for m in first["maybe"]) and r["has_style"]


def test_sides_turned_keep_the_same_table():
    from app.modules.prioritization.application.links import _turn
    f = {"a": 1, "b": 2, "k": 8, "n": 10, "rest_k": 4, "rest_n": 20, "gap": 0.6}
    _turn(f)
    assert (f["a"], f["b"], f["k"], f["n"], f["rest_k"], f["rest_n"]) == (2, 1, 8, 12, 2, 18)


def test_certainty_and_past_purchases(survey):
    s, pid = survey
    r = answer_checks(s, pid)
    i = r["intent"]
    assert (i["all"]["k"], i["all"]["n"]) == (30, 39) and i["sure"]["k"] == 10
    assert i["fans_not_buyers"] == 10 and i["margin"]["holds"] and i["margin"]["one_in"] >= 10
    assert not answer_checks(s, pid, 0.9)["intent"]["margin"]["holds"]
    assert r["versions"][0]["differs"] is False and r["repeat"] is None and r["price"] is None


def test_deeds_need_a_threshold_and_people(survey):
    s, pid = survey
    claim = "Готові платити за яскраву сумку"
    s.add(SignalRow(project_id=pid, key="S1", theme_key="T1", title="Ціна", claim=claim, level=2, level_label="сигнал", reasons=[], n_respondents=6,
                    claim_kind="future", extra={"words_level": 3, "people": [f"W{i:02d}" for i in range(6)]}))
    s.commit()
    resettle(s, pid)
    x = signal_rows(s, pid)[0]
    assert x.level == 2 and x.extra["own_only"] and any("Стеля рівня" in r for r in x.reasons)
    with pytest.raises(ValueError):
        add_behavior_test(s, pid, claim, 6, "Передзамовлення", p0=0, planned=100)
    few = add_behavior_test(s, pid, claim, 6, "Передзамовлення", p0=0.02, p1=0.04, audience="strangers")
    assert few["planned"] == 391 and few["threshold_at"]
    assert finish_behavior_test(s, pid, few["id"], seen=50, did=4)["outcome"] == "few" and signal_rows(s, pid)[0].level == 2
    ok = add_behavior_test(s, pid, claim, 6, "Передзамовлення ще раз", p0=0.02, p1=0.04, audience="strangers")
    assert finish_behavior_test(s, pid, ok["id"], seen=400, did=24)["outcome"] == "passed" and signal_rows(s, pid)[0].level == 4
    with pytest.raises(ValueError):
        drop_behavior_test(s, pid, ok["id"])
    bad = add_behavior_test(s, pid, claim, 6, "Другий канал", p0=0.02, p1=0.04)
    assert finish_behavior_test(s, pid, bad["id"], seen=400, did=2)["outcome"] == "failed" and signal_rows(s, pid)[0].level == 1
    assert len(behavior_tests(s, pid)) == 3 and len(signals(s, pid)["signals"][0]["tests"]) == 3


def test_person_can_correct_the_kind(survey):
    s, pid = survey
    s.add(SignalRow(project_id=pid, key="S2", theme_key="T2", title="Досвід", claim="Ремінець рветься", level=2, level_label="сигнал", reasons=[], n_respondents=9,
                    claim_kind="cause", extra={"words_level": 3, "people": ["W20", "W21", "W22"]}))
    s.commit()
    resettle(s, pid)
    row = signal_rows(s, pid)[0]
    assert row.level == 2
    set_kind(s, pid, row.id, "experience")
    assert signal_rows(s, pid)[0].level == 3 and row.kind_by == "person" and not any("Стеля" in r for r in row.reasons)


def test_hypotheses_come_from_the_meeting(client, project, analyst):
    from app.shared.events import publish
    pid = project["other_id"]
    with SessionLocal() as s:
        for _ in range(2):
            publish(s, "HypothesisProposed", {"project_id": pid, "text": "Люди носять сумку в руках", "step": 1, "topic": "Для кого"})
        from app.modules.survey_plan.api import get_plan
        assert [h["text"] for h in get_plan(s, pid)["hypotheses"]] == ["Люди носять сумку в руках"]


def test_routes(client, project, analyst, viewer):
    url = f"/api/projects/{project['id']}"
    for path in ("links", "words", "assumptions", "behavior-tests", "people", "plan/checks"):
        assert client.get(f"{url}/{path}", headers=viewer).status_code == 200, path
    assert client.post(f"{url}/behavior-tests", headers=viewer, json={"claim": "x", "rung": 6, "what": "передзамовлення", "p0": 0.02, "planned": 10}).status_code == 403
    assert client.post(f"{url}/behavior-tests", headers=analyst, json={"claim": "x", "rung": 1, "what": "передзамовлення", "p0": 0.02, "planned": 10}).status_code == 422


def test_the_same_question_asked_twice_is_not_a_link(survey):
    s, pid = survey
    asked = links(s, pid)["tested"]
    save_plan(s, pid, {**PLAN, "questions": [{**q, "method": "repeat", "of": "Q3"} if q["id"] == "Q7" else q for q in PLAN["questions"]]})
    r = links(s, pid)
    assert 0 < r["tested"] < asked
    assert not any("Q7" in (x["a"]["q"], x["b"]["q"]) for x in r["links"] + r["weak"])


def test_weak_coincidences_stand_apart(survey):
    s, pid = survey
    r = links(s, pid)
    assert len(r["weak"]) <= 6 and all(x["p"] <= 0.05 and x["q"] > r["fdr"] and x["maybe"] for x in r["weak"])


def test_yes_and_no_are_checked_once():
    from app.modules.prioritization.application.links import _no_mirrors
    yes, no = {"q": "Q1", "v": [True, False, None]}, {"q": "Q1", "v": [False, True, None]}
    other = {"q": "Q2", "v": [False, True, None]}
    assert _no_mirrors([yes, no, other]) == [yes, other]
