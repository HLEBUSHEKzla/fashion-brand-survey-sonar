"""Контрольні приклади методик грошей і речей. Числа ті самі, що в реєстрі."""
import pytest

from app.modules.methods.api import bigger_order, chance_at_least, season_result
from app.modules.methods.domain.registry_goods import GOODS_METHODS


def test_season_at_full_price():
    r = season_result(100, 500, 900, 600)
    assert r["result"] == pytest.approx(31000) and r["all_full"] == 40000 and r["share"] == 0.7
    with pytest.raises(ValueError):
        season_result(1, 1, 1, 1, 1.2)


def test_chance_at_least():
    assert chance_at_least(20, 90, 130, 90) == pytest.approx(0.364, abs=0.001) and chance_at_least(130, 90, 20, 90) == chance_at_least(20, 90, 130, 90)
    assert chance_at_least(20, 90, 130, 20) == 1 and chance_at_least(20, 90, 130, 131) == 0 and chance_at_least(5, 5, 5, 5) == 1
    assert chance_at_least(20, 20, 130, 75) == pytest.approx(0.25) and chance_at_least(20, 130, 130, 75) == pytest.approx(0.75)
    with pytest.raises(ValueError):
        chance_at_least(20, 200, 130, 90)


def test_bigger_order():
    r = bigger_order(120, 48000, 150)
    assert (r["units"], r["money"]) == (600, 240000) and r["weeks"] == pytest.approx(17.33, abs=0.01) and bigger_order(1, 1, None)["weeks"] is None


def test_goods_methods_have_sources():
    assert len({m.method_id for m in GOODS_METHODS}) == 3 and all(m.source_title and m.source_url.startswith("http") for m in GOODS_METHODS)
