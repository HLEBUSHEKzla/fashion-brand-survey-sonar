"""Анкета питає про минуле, а не лише про мрії."""
import pytest

from app.modules.methods.api import param
from app.modules.survey_plan.domain.starter import MIN_PAST, add_check, balance, missing_checks, starter_plan


def test_threshold_is_the_same_as_in_the_registry():
    assert MIN_PAST == param("plan_balance", "min_past")


def test_draft_is_balanced_and_ordered():
    plan = starter_plan("сумки", ["Сумки незручно носити в транспорті"])
    b = balance(plan)
    assert b["past_questions"] >= 2 and b["hypothetical_questions"] == 0 and b["certainty_questions"] == 1 and b["style_questions"] == 1
    kinds = [q.get("method") for q in plan["questions"]]
    assert kinds[0] == "bought" and kinds.index("intent") > kinds.index("past")
    intent = next(q for q in plan["questions"] if q.get("method") == "intent")
    assert next(q for q in plan["questions"] if q.get("method") == "certainty")["of"] == intent["id"]
    assert "колгот" not in str(plan).lower() and plan["hypotheses"][0]["id"] == "H1"


def test_hypothetical_question_is_noticed():
    b = balance({"questions": [{"id": "Q1", "text": "Чи купили б ви таку сумку?"}, {"id": "Q2", "text": "Яку сумку ви купили востаннє?"}]})
    assert b["hypothetical_questions"] == 1 and b["past_questions"] == 1


def test_checks_go_next_to_the_intent():
    plan = {"questions": [{"id": "Q1", "text": "Яку сумку ви купили востаннє?", "type": "open"}, {"id": "Q2", "text": "Чи купили б ви таку?", "type": "single"},
                          {"id": "Q3", "text": "Ваш вік?", "type": "single"}]}
    assert "certainty" in missing_checks(plan)
    got = add_check(plan, "certainty", "сумки")
    assert [q["id"] for q in got["questions"]] == ["Q1", "Q2", "Q4", "Q3"] and got["questions"][2]["of"] == "Q2"
    with pytest.raises(ValueError):
        add_check({"questions": [{"id": "Q1", "text": "Ваш вік?"}]}, "certainty", "сумки")
