"""Критерій гіпотези рахує код: вигадане питання, мала група і суперечність не дають вердикту."""
from app.modules.prioritization.application.closed import Condition, Formula, Group, Metric, check_formula
from app.modules.prioritization.application.commands import with_numbers

QUESTIONS = {"Q1": {"type": "single", "text": "", "options": ["колір", "ціна"]}, "Q2": {"type": "likert", "text": ""}}
ROWS = [{"Q1": "колір", "Q2": "5"}] * 7 + [{"Q1": "ціна", "Q2": "1"}] * 3


def formula(qid="Q1", options=("колір",), support=0.4, refute=0.25, **f):
    left = Metric(measure="share", question_id=qid, options=list(options), **f)
    return Formula(hypothesis_id="H1", support=Group(logic="all", conditions=[Condition(left=left, op=">=", value=support)]),
                   refute=Group(logic="all", conditions=[Condition(left=left, op="<", value=refute)]))


def test_criterion_is_met():
    r = check_formula(formula(), ROWS, None, QUESTIONS)
    assert r["verdict"] == "supported" and "7 з 10" in r["checks"][0]["text"]


def test_invented_question_or_option_gives_no_verdict():
    assert check_formula(formula(qid="Q9"), ROWS, None, QUESTIONS)["verdict"] == "unknown"
    assert check_formula(formula(options=("запах",)), ROWS, None, QUESTIONS)["verdict"] == "unknown"


def test_small_subgroup_gives_no_verdict():
    r = check_formula(formula(qid="Q2", options=("1",), filter_question_id="Q1", filter_options=["ціна"]), ROWS, None, QUESTIONS)
    assert r["verdict"] == "unknown" and r["checks"][0]["small"]


def test_numbers_outweigh_impression():
    status, why = with_numbers("supported", "Багато цитат.", {"verdict": "contradicted"})
    assert status == "contradicted" and "інше" in why
    assert with_numbers("supported", "", {"verdict": "unknown"})[0] == "not_enough"
    assert with_numbers("supported", "", None)[0] == "supported"


def test_codebook_example_must_be_somebody_words():
    from app.modules.coding.application.commands import link_examples

    frags = [{"code": "F01-Q2", "text": "До обіду вони сповзають, підтягую.", "speaker_role": "respondent"},
             {"code": "I01-001", "text": "Чи тиснуть вони?", "speaker_role": "interviewer"}]
    codes = [{"id": "A", "example": "вони сповзають"}, {"id": "B", "example": "постійно з'їжджають"}, {"id": "C", "example": "Чи тиснуть вони?"}]
    out = {c["id"]: c for c in link_examples(codes, frags)}
    assert out["A"]["example_source"] == "F01-Q2"
    assert out["B"]["example"] == "" and out["C"]["example"] == ""


def test_groups_are_compared_only_by_planned_question(monkeypatch):
    from app.modules.prioritization.application import closed as c

    questions = {"Q1": {"type": "single", "text": "слухає?", "options": ["так", "ні"]},
                 "Q2": {"type": "single", "text": "головне", "options": ["колір", "ціна"]},
                 "Q3": {"type": "likert", "text": "дропи"}}
    rows = [{"Q1": "так", "Q2": "колір", "Q3": "5"}] * 8 + [{"Q1": "ні", "Q2": "ціна", "Q3": "3"}] * 8
    monkeypatch.setattr(c, "_forms", lambda s, pid: (rows, [], questions))
    r = c.group_contrasts(None, 1, "Q1")
    assert {d["question"] for d in r["differences"]} == {"Q2", "Q3"} and all(d["q"] < 0.01 for d in r["differences"])
    same = [{"Q1": "так" if i % 2 else "ні", "Q2": "колір" if i % 4 < 2 else "ціна", "Q3": "3"} for i in range(16)]
    monkeypatch.setattr(c, "_forms", lambda s, pid: (same, [], questions))
    assert c.group_contrasts(None, 1, "Q1")["differences"] == []


def test_reason_for_no_verdict_is_honest():
    few = with_numbers("not_enough", "", {"verdict": "unknown", "checks": [{"small": True}]})[1]
    partly = with_numbers("not_enough", "", {"verdict": "unknown", "checks": [{"small": False}]})[1]
    assert "замало відповідей" in few and "замало" not in partly and "частину критерію" in partly


def test_criteria_are_translated_with_goals_at_hand(monkeypatch):
    """Групу «домашні візерунки» команда розписує в цілях, а не в самій гіпотезі."""
    from types import SimpleNamespace

    from app.modules.prioritization.application import closed as c

    seen = {}
    plan = {"goals": [{"id": "G1", "text": "горошок, клітинка"}], "hypotheses": [{"id": "H1", "text": "домашні візерунки"}],
            "questions": [{"id": "Q1", "type": "multi", "text": "які", "options": ["горошок", "клітинка"]}]}
    monkeypatch.setattr(c, "get_plan", lambda s, pid: plan)
    monkeypatch.setattr(c, "get_gateway", lambda: SimpleNamespace(run=lambda **kw: seen.update(kw) or SimpleNamespace(parsed=c.FormalizeOut(items=[]))))
    c.formalize(None, 1)
    assert "горошок, клітинка" in seen["user"].split("<questions>")[0]
