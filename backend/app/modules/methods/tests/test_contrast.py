import pytest

from app.modules.methods.api import benjamini_hochberg, fisher_exact


def test_lady_tasting_tea():
    # класичний приклад Фішера: 3 з 4 вгаданих чашок, двобічне p = 0,486
    assert fisher_exact(3, 4, 1, 4) == pytest.approx(0.4857, abs=1e-4)
    assert fisher_exact(4, 4, 0, 4) == pytest.approx(2 / 70)


def test_same_as_table_from_textbook():
    # 1 з 10 проти 11 з 14 (приклад з Вікіпедії): 0,002759
    assert fisher_exact(1, 10, 11, 14) == pytest.approx(0.002759, abs=1e-6)


def test_benjamini_hochberg_keeps_order_and_grows():
    q = benjamini_hochberg([0.01, 0.04, 0.03, 0.005])
    assert q == pytest.approx([0.02, 0.04, 0.04, 0.02])
    assert all(a >= b for a, b in zip(q, [0.01, 0.04, 0.03, 0.005]))


def test_impossible_table():
    with pytest.raises(ValueError):
        fisher_exact(5, 4, 0, 4)
