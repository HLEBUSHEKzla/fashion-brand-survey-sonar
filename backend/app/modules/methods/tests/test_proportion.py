import pytest

from app.modules.methods.api import wilson_interval


def test_wilson_reference_values():
    # контрольні значення: 10 з 20 → 0,299–0,701; 0 з 10 → 0–0,278
    assert wilson_interval(10, 20) == pytest.approx((0.2993, 0.7007), abs=1e-3)
    assert wilson_interval(0, 10) == pytest.approx((0.0, 0.2775), abs=1e-3)


def test_wilson_rejects_bad_input():
    with pytest.raises(ValueError):
        wilson_interval(5, 3)
