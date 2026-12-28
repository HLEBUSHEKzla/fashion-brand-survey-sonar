from app.modules.methods.api import criteria as c

ROWS = [{"Q1": "колір", "Q2": "4", "Q3": "чорний; салатовий"}, {"Q1": "колір", "Q2": "5", "Q3": "чорний"},
        {"Q1": "ціна", "Q2": "2", "Q3": "салатовий, блакитний"}, {"Q1": "колір", "Q2": "4", "Q3": ""},
        {"Q1": "склад", "Q2": "1", "Q3": "сірий"}, {"Q1": "колір", "Q2": "", "Q3": "чорний"}]


def test_share_counts_only_those_who_answered():
    v = c.share(ROWS, "Q3", ["салатовий"])
    assert (v.k, v.n) == (2, 5) and v.low < 0.4 < v.high


def test_option_with_comma_inside_is_not_split():
    rows = [{"Q": "ні, але хотіла б"}, {"Q": "ні, і мене таке не цікавить"}, {"Q": "так"}]
    assert c.share(rows, "Q", ["ні, але хотіла б"]).k == 1
    assert c.share(rows, "Q", ["так", "ні, але хотіла б"]).k == 2


def test_scale_share_and_mean():
    assert c.share(ROWS, "Q2", ["4", "5"]).k == 3
    assert round(c.average(ROWS, "Q2", "mean").value, 2) == 3.2


def test_subgroup_and_extremes():
    assert len(c.subset(ROWS, "Q1", ["колір"])) == 4
    assert c.extreme_share(ROWS, "Q1", ["ціна", "колір"], largest=True).k == 4


def test_small_group_is_not_compared():
    few = c.share(ROWS[:3], "Q1", ["колір"])
    assert c.holds(few, ">=", c.Value(0.4, 0)) is None


def test_threshold_inside_interval_is_shaky():
    v = c.share(ROWS, "Q1", ["колір"])
    assert c.holds(v, ">=", c.Value(0.4, 0)) is True and c.shaky(v, c.Value(0.4, 0))
    assert not c.shaky(v, c.Value(0.05, 0))


def test_unknown_condition_does_not_decide():
    assert c.combine([True, None], "all") is None
    assert c.combine([False, None], "all") is False
    assert c.combine([True, None], "any") is True
    assert c.verdict(None, False) == "unknown" and c.verdict(False, False) == "between"
    assert c.verdict(True, True) == "conflict"
