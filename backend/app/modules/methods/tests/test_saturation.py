import pytest

from app.modules.methods.api import guest_saturation, new_codes_per_interview


def test_known_saturation_point():
    # База 4 інтерв'ю = 30 кодів. Серії: 5–6 → 3/30, 6–7 → 2/30, 7–8 → 1/30 ≤ 5%.
    r = guest_saturation([10, 8, 6, 6, 2, 1, 1, 0, 1, 0])
    assert r.base_codes == 30
    assert [round(s.new_info, 4) for s in r.steps[:3]] == [0.1, 0.0667, 0.0333]
    assert r.saturation is not None
    assert (r.saturation.run_start, r.saturation.run_end) == (7, 8)
    assert r.saturation.label == "6+2"
    assert "6+2" in r.summary


def test_sets_input_equals_counts_input():
    interviews = [{"a", "b"}, {"b", "c"}, {"d"}, {"a", "e"}, {"f"}, {"a"}, {"b"}]
    assert new_codes_per_interview(interviews) == [2, 1, 1, 1, 1, 0, 0]
    r = guest_saturation(interviews)
    assert r.base_codes == 5
    assert r.saturation.label == "5+2"  # серія 6–7 не дала нових кодів


def test_not_reached():
    r = guest_saturation([5, 5, 5, 5, 3, 3, 3])
    assert r.saturation is None and not r.reached


def test_threshold_boundary_is_inclusive():
    # 2/40 = рівно 5%
    r = guest_saturation([10, 10, 10, 10, 1, 1])
    assert r.saturation.new_info == pytest.approx(0.05)


def test_too_few_interviews():
    with pytest.raises(ValueError):
        guest_saturation([3, 2, 1, 1, 1])
