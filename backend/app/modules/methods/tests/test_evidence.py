import pytest

from app.modules.methods.api import Evidence, EvidenceLevel, count_by_source, evidence_level


def ev(src, rid=None, **kw):
    return Evidence(source_type=src, respondent_id=rid, **kw)


def test_single_respondent_is_hypothesis():
    r = evidence_level([ev("interview", "r1"), ev("interview", "r1")])
    assert r.level is EvidenceLevel.HYPOTHESIS and r.label == "гіпотеза"


def test_only_team_and_web_is_hypothesis():
    r = evidence_level([ev("team"), ev("web"), ev("knowledge_base")])
    assert r.level is EvidenceLevel.HYPOTHESIS
    assert any("команди" in x for x in r.reasons)


def test_three_respondents_one_type_is_signal():
    r = evidence_level([ev("interview", f"r{i}") for i in range(3)])
    assert r.level is EvidenceLevel.SIGNAL
    assert any("тріангуляції немає" in x for x in r.reasons)


def test_triangulation_confirms():
    r = evidence_level([ev("interview", "r1"), ev("interview", "r2"), ev("form", "r3")])
    assert r.level is EvidenceLevel.CONFIRMED and r.label == "підтверджено"


def test_qual_plus_quant_confirms():
    r = evidence_level([ev("interview", "r1"), ev("interview", "r2"), ev("survey", "r3")])
    assert r.level is EvidenceLevel.CONFIRMED
    assert any("якісні й кількісні" in x for x in r.reasons)


def test_unverified_transcript_cannot_be_sole_support_of_confirmed():
    items = [
        ev("interview", "r1"),
        ev("interview", "r2"),
        ev("transcript", "r3", verified=False),
        ev("transcript", "r4", verified=False),
    ]
    r = evidence_level(items)
    assert r.level is EvidenceLevel.SIGNAL
    assert any("незвіреній розшифровці" in x for x in r.reasons)

    items[2] = ev("transcript", "r3", verified=True)
    assert evidence_level(items).level is EvidenceLevel.CONFIRMED


def test_fragile_signal_stays_hypothesis():
    items = [ev("interview", "r1")] * 5 + [ev("interview", "r2"), ev("form", "r3")]
    r = evidence_level(items)
    assert r.fragile and r.level is EvidenceLevel.HYPOTHESIS


def test_loo_fragile_flag():
    items = [ev("interview", f"r{i}") for i in range(4)]
    r = evidence_level(items, loo_fragile=True)
    assert r.level is EvidenceLevel.HYPOTHESIS and r.fragile


def test_counter_evidence_lowers_one_level():
    items = [ev("interview", f"r{i}") for i in range(3)] + [ev("form", "r9")]
    assert evidence_level(items).level is EvidenceLevel.CONFIRMED
    items += [ev("interview", "c1", supports=False), ev("interview", "c2", supports=False)]
    r = evidence_level(items)  # 2 / 4 ≥ 1/3
    assert r.level is EvidenceLevel.SIGNAL
    assert r.counter_share == pytest.approx(0.5)


def test_counter_evidence_below_third_keeps_level():
    items = [ev("interview", f"r{i}") for i in range(4)] + [ev("interview", "c1", supports=False)]
    assert evidence_level(items).level is EvidenceLevel.SIGNAL  # 1/4 < 1/3


def test_behavior_verified():
    items = [ev("interview", f"r{i}") for i in range(3)] + [ev("behavior", "b1")]
    r = evidence_level(items)
    assert r.level is EvidenceLevel.BEHAVIOR_VERIFIED and r.label == "перевірено поведінкою"


def test_unknown_source_type():
    with pytest.raises(ValueError):
        ev("rumour", "r1")


def test_count_by_source():
    items = [ev("interview", "r1"), ev("interview", "r1"), ev("form", "r2"), ev("web")]
    assert count_by_source(items) == {"form": 1, "interview": 1}
