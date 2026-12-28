import pytest

from app.modules.methods.api import chance_agreement, i_cvi, item_cvi, plan_cvi, s_cvi_ave


def test_three_of_four_experts():
    # Polit, Beck, Owen (2007), табл. 1: N=4, A=3 → I-CVI .75, pc .25, k* .67
    r = item_cvi([4, 3, 2, 4])
    assert r.i_cvi == 0.75
    assert r.pc == pytest.approx(0.25)
    assert r.kappa_star == pytest.approx(0.667, abs=1e-3)
    assert r.passed is False  # 0.75 < 0.78


def test_three_experts_all_relevant():
    r = item_cvi([3, 4, 4])
    assert r.i_cvi == 1.0 and r.pc == pytest.approx(0.125) and r.kappa_star == 1.0 and r.passed


def test_two_of_three_experts():
    # N=3, A=2 → I-CVI .67, pc .375, k* .47
    r = item_cvi([4, 4, 1])
    assert r.pc == pytest.approx(0.375)
    assert r.kappa_star == pytest.approx(0.47, abs=0.01)
    assert not r.passed


def test_requires_three_experts():
    with pytest.raises(ValueError):
        i_cvi([4, 4])


def test_rejects_out_of_scale():
    with pytest.raises(ValueError):
        i_cvi([4, 5, 3])


def test_s_cvi_ave_and_plan_verdict():
    items = [[4, 4, 3], [4, 3, 2], [4, 4, 4]]
    assert s_cvi_ave(items) == pytest.approx((1 + 2 / 3 + 1) / 3)
    plan = plan_cvi(items)
    assert plan.method == "S-CVI/Ave"
    assert plan.passed is False  # 0.889 < 0.90
    assert [i.passed for i in plan.items] == [True, False, True]


def test_chance_agreement_formula():
    assert chance_agreement(5, 5) == pytest.approx(1 / 32)
