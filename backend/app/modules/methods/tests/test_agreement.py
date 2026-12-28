import pytest

from app.modules.methods.api import (
    cohen_kappa,
    krippendorff_alpha_nominal,
    landis_koch_band,
    needs_recode,
)


def test_cohen_kappa_textbook():
    # Класичний приклад: 50 заявок, так/так 20, так/ні 5, ні/так 10, ні/ні 15 → κ = 0.4
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert cohen_kappa(a, b) == pytest.approx(0.4)


def test_cohen_kappa_perfect_and_constant():
    assert cohen_kappa([1, 0, 1], [1, 0, 1]) == 1.0
    assert cohen_kappa([1, 1], [1, 1]) == 1.0


def test_cohen_kappa_length_mismatch():
    with pytest.raises(ValueError):
        cohen_kappa([1], [1, 0])


def test_krippendorff_alpha_reference_example():
    # Krippendorff (2011), «Computing Krippendorff's Alpha-Reliability», номінальні дані: α = 0.743
    a = [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None]
    b = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3]
    c = [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None]
    d = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None]
    assert krippendorff_alpha_nominal(list(zip(a, b, c, d))) == pytest.approx(0.743, abs=1e-3)


def test_krippendorff_alpha_perfect():
    assert krippendorff_alpha_nominal([["x", "x", "x"], ["y", "y", None]]) == 1.0


def test_landis_koch_and_recode():
    assert landis_koch_band(0.65) == "суттєва"
    assert landis_koch_band(0.85) == "майже повна"
    assert landis_koch_band(-0.1) == "погана"
    assert needs_recode(0.60) and not needs_recode(0.61)
