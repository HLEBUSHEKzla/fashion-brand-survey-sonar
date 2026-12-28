import pytest

from app.modules.methods.api import mean_profile, osgood_d, rank_by_distance


def test_osgood_d():
    assert osgood_d([1, 2, 3], [4, 6, 3]) == pytest.approx(5.0)


def test_profiles_must_share_pairs():
    with pytest.raises(ValueError):
        osgood_d({"ніжний–зухвалий": 1}, {"дешевий–дорогий": 1})
    with pytest.raises(ValueError):
        osgood_d([1, 2], [1, 2, 3])


def test_mean_profile_and_ranking():
    target = {"ніжний–зухвалий": 2.0, "простий–вишуканий": 6.0}
    board_a = mean_profile([{"ніжний–зухвалий": 2, "простий–вишуканий": 5}, {"ніжний–зухвалий": 2, "простий–вишуканий": 7}])
    board_b = {"ніжний–зухвалий": 6.0, "простий–вишуканий": 3.0}
    ranked = rank_by_distance(target, {"A": board_a, "B": board_b})
    assert ranked[0] == ("A", 0.0)
    assert ranked[1][1] == pytest.approx(5.0)
