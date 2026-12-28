from app.modules.analysis.domain.chance import discovery_curve, overlap_threshold


def test_dominant_topic_overlap_can_be_pure_chance():
    # 70% корпусу в одній темі: збіг 70% нічого не доводить
    assert overlap_threshold([0] * 70 + [1] * 30, 20) >= 0.7


def test_even_topics_have_lower_threshold():
    assert overlap_threshold([0, 1, 2, 3] * 50, 40) < 0.45


def test_curve_does_not_depend_on_given_order():
    a = [{"x", "y"}, {"x"}, {"z"}, {"x", "z"}]
    c = discovery_curve(a)
    assert abs(sum(c) - 3) < 0.05 and c[0] > c[-1]
