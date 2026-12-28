import pytest

from app.modules.methods.api import Concern, confidence, min_supporters, paired_p_value
from app.modules.methods.domain.calculators.noise import binom_tail


@pytest.mark.parametrize("n,expected", [(12, 3), (20, 4), (40, 5), (80, 8), (150, 13)])
def test_threshold_grows_with_sample(n, expected):
    assert min_supporters(n, 0.05) == expected


def test_two_supporters_appear_from_noise():
    assert binom_tail(40, 0.05, 2) == pytest.approx(0.60, abs=0.01)


def test_paired_comparison():
    assert paired_p_value(9, 1) == pytest.approx(0.021, abs=1e-3)
    assert paired_p_value(4, 0) == pytest.approx(0.125)
    assert paired_p_value(0, 0) == 1.0


def test_confidence_drops_once_per_component():
    assert confidence([]) == "висока"
    twice = [Concern("method", True, "а"), Concern("method", True, "б")]
    assert confidence(twice) == "помірна"
    assert confidence([Concern(c, True, "х") for c in ("method", "coherence", "adequacy", "relevance")]) == "дуже низька"
    assert confidence([Concern("relevance", False, "х")]) == "висока"
