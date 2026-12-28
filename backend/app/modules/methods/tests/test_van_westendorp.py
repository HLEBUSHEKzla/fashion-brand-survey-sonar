import pytest

from app.modules.methods.api import cumulative_curves, van_westendorp


def test_curves_are_inverted_for_cheap():
    c = cumulative_curves([10, 20], [20, 30], [30, 40], [40, 50])
    assert c.prices == [10, 20, 30, 40, 50]
    assert c.curves["too_cheap"] == [1.0, 0.5, 0.0, 0.0, 0.0]  # спадна
    assert c.curves["too_expensive"] == [0.0, 0.0, 0.0, 0.5, 1.0]  # зростаюча


def test_known_intersections():
    # «занадто дешево» ≥ p: 1, .75, .5, .25, 0 на 10..50; «дорого» ≤ p: 0, .25, .5, ... → PMC = 30.
    # «занадто дорого» ≤ p на 10..60: 0, 0, .25, .5, .75, 1 → OPP між 30 і 40: 35.
    r = van_westendorp(
        too_cheap=[10, 20, 30, 40],
        cheap=[30, 40, 50, 60],
        expensive=[20, 30, 40, 50],
        too_expensive=[30, 40, 50, 60],
    )
    assert r.pmc == pytest.approx(30.0)
    assert r.opp == pytest.approx(35.0)
    # «дешево» ≥ p: 1,1,1,.75,.5,.25; «занадто дорого»: 0,0,.25,.5,.75,1 → PME = 45
    assert r.pme == pytest.approx(45.0)
    # «дешево» × «дорого» (0,.25,.5,.75,1,1): IPP = 40
    assert r.ipp == pytest.approx(40.0)
    assert r.acceptable_range == (pytest.approx(30.0), pytest.approx(45.0))


def test_plateau_takes_midpoint():
    # Сітка 10, 20, 30, 35, 40, 50: «занадто дешево» і «занадто дорого» обидві 0 на 30..35.
    r = van_westendorp(too_cheap=[10, 20], cheap=[20, 35], expensive=[30, 40], too_expensive=[40, 50])
    assert r.opp == pytest.approx(32.5)


def test_empty_list():
    with pytest.raises(ValueError):
        van_westendorp([], [1], [2], [3])
