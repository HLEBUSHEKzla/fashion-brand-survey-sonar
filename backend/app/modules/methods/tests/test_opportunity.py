import pytest

from app.modules.methods.api import (
    opportunity,
    opportunity_from_ratings,
    rank_opportunities,
    top_box_score,
)


def test_top_box_scale_0_10():
    assert top_box_score([5, 4, 3, 2, 1]) == pytest.approx(4.0)
    with pytest.raises(ValueError):
        top_box_score([6])


def test_capped_and_uncapped():
    assert opportunity(8, 3) == 13
    assert opportunity(8, 3, capped=False) == 13
    assert opportunity(4, 9) == 4  # max(Imp − Sat, 0)
    assert opportunity(4, 9, capped=False) == -1  # Strategyn без обмеження


def test_from_ratings_with_ci():
    imp = [5, 5, 4, 4, 4, 5, 3, 2, 5, 4]  # 8/10 → 8
    sat = [2, 3, 4, 1, 2, 2, 3, 5, 1, 2]  # 2/10 → 2
    r = opportunity_from_ratings(imp, sat, n_boot=500, seed=7)
    assert (r.importance, r.satisfaction) == (pytest.approx(8.0), pytest.approx(2.0))
    assert r.opportunity == pytest.approx(14.0)
    assert r.ci[0] <= r.opportunity <= r.ci[1]
    # той самий seed — той самий результат
    assert opportunity_from_ratings(imp, sat, n_boot=500, seed=7).ci == r.ci


def test_ranking():
    ranked = rank_opportunities(
        {
            "швидка доставка": ([5, 5, 5, 4], [1, 2, 2, 1]),
            "упаковка": ([3, 3, 4, 2], [4, 5, 4, 5]),
        }
    )
    assert [k for k, _ in ranked] == ["швидка доставка", "упаковка"]


def test_paired_ratings_required():
    with pytest.raises(ValueError):
        opportunity_from_ratings([5, 4], [1])
