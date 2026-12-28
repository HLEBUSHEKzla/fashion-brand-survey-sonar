import pytest

from app.modules.methods.api import (
    analyze_attribute,
    category_counts,
    classify_respondents,
    dominant_category,
    kano_category,
    satisfaction_coefficients,
)

ANS = ["like", "must_be", "neutral", "live_with", "dislike"]
# Таблиця з ТЗ (А8): рядок — функціональне, стовпець — дисфункціональне.
TZ_TABLE = [
    "Q A A A O",
    "R I I I M",
    "R I I I M",
    "R I I I M",
    "R R R R Q",
]


def test_full_evaluation_table():
    for f, row in zip(ANS, TZ_TABLE):
        for d, expected in zip(ANS, row.split()):
            assert kano_category(f, d) == expected, (f, d)


def test_unknown_answer():
    with pytest.raises(ValueError):
        kano_category("love", "dislike")


def _pairs():
    return (
        [("like", "neutral")] * 3  # A
        + [("like", "dislike")] * 2  # O
        + [("neutral", "dislike")] * 4  # M
        + [("neutral", "neutral")]  # I
    )


def test_coefficients_and_dominant():
    counts = category_counts(classify_respondents(_pairs()))
    assert counts == {"A": 3, "O": 2, "M": 4, "I": 1, "R": 0, "Q": 0}
    cs_plus, cs_minus = satisfaction_coefficients(counts)
    assert cs_plus == pytest.approx(0.5)
    assert cs_minus == pytest.approx(-0.6)
    assert dominant_category(counts) == ("M", False)


def test_tie_is_reported():
    assert dominant_category({"A": 2, "O": 0, "M": 2, "I": 1}) == ("M", True)


def test_analyze_attribute_ci_and_review_flag():
    r = analyze_attribute(_pairs(), n_boot=500, seed=1)
    assert r.category == "M" and r.n == 10
    assert r.cs_plus_ci[0] <= r.cs_plus <= r.cs_plus_ci[1]
    assert r.cs_minus_ci[0] <= r.cs_minus <= r.cs_minus_ci[1]
    assert not r.needs_review

    noisy = _pairs() + [("dislike", "like")] * 3  # R
    assert analyze_attribute(noisy, n_boot=100).needs_review


def test_reverse_majority_is_not_hidden():
    assert dominant_category({"A": 0, "O": 0, "M": 4, "I": 6, "R": 40, "Q": 0}) == ("R", False)


def test_fong():
    from app.modules.methods.domain.calculators.kano import fong_significant

    # n = 100, 40 проти 20: 1,65·√(60·140/200) ≈ 10,7 < 20
    assert fong_significant({"A": 40, "O": 20, "M": 15, "I": 15, "R": 5, "Q": 5})
    assert not fong_significant({"A": 28, "O": 25, "M": 22, "I": 15, "R": 5, "Q": 5})
