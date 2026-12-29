"""Рахунок грошей на контрольних прикладах із ТЗ і на крайніх випадках."""
import pytest

from app.modules.finance.domain.plan import MONTHS, average_net, channel_rows, half_sold, lowest_when_slow, months, scenario, solve

BASE = {"material": 250.0, "work": 120.0, "packaging": 30.0, "defects": 0.0, "inflation": 0.0, "price": 1200.0, "tax": 0.05, "acquiring": 0.02, "ads": 0.16, "batch": 200.0,
        "samples": 20000.0, "shoot": 30000.0, "trademark": 10000.0, "fixed": 60000.0, "own": 300000.0, "sales": 150.0, "payout": 0.0}


def test_control_example():
    """P = 1200, C = 400, відсотки разом 23%: N = 924, m = 524, нуль від 115 штук."""
    r = solve(BASE, [])
    assert (r["cost"], round(r["net"], 6), round(r["left"], 6)) == (400, 924, 524)
    assert r["break_even"] == {"units": 115, "revenue": 138000}
    assert r["markup"]["markup"] == 3 and round(r["markup"]["price_for_target"]) == 1320
    price = next(d for d in r["drivers"] if d["key"] == "price")
    assert round(price["up"], 1) == 616.4 and r["drivers"][0]["key"] == "price"


def test_unprofitable_item_never_breaks_even():
    r = solve({**BASE, "price": 450.0}, [])
    assert r["left"] < 0 and r["break_even"] is None and r["scenarios"]["fast"]["payback_month"] is None


def test_channels_are_weighted_by_share():
    ch = [{"name": "сайт", "share": 75, "commission": 0, "delivery": 0, "cod": 0}, {"name": "майданчик", "share": 25, "commission": 40, "delivery": 60, "cod": 20}]
    rows = channel_rows(BASE, ch)
    assert round(rows[1]["net"]) == 364 and rows[1]["left"] < 0
    assert average_net(rows) == pytest.approx(0.75 * 924 + 0.25 * 364)
    assert average_net([{**r, "share": 0} for r in rows]) == pytest.approx((924 + 364) / 2)


def test_stock_never_goes_negative_and_the_batch_is_reordered():
    rows = months(BASE, 924, 400, 1.0)
    assert len(rows) == MONTHS and all(r["stock"] >= 0 for r in rows)
    assert rows[1]["batch"] == 80000 and rows[-1]["batch"] == 0
    assert sum(r["sold"] for r in rows) <= 200 * (1 + sum(r["batch"] > 0 for r in rows[1:]))


def test_slow_is_worse_than_plan():
    a, b = scenario(BASE, 924, 400, 0.5), scenario(BASE, 924, 400, 1.0)
    assert a["lowest"] < b["lowest"] and a["rows"][-1]["balance"] < b["rows"][-1]["balance"]
    assert b["lowest"] == pytest.approx(lowest_when_slow(BASE, []))


def test_no_fixed_costs_and_half_sold():
    r = solve({**BASE, "fixed": 0.0}, [])
    assert r["reserve_months"] is None and r["break_even"]["units"] == 0
    assert half_sold(BASE, 924, 80000, 200) == {"result": 100 * 924 - 80000, "gap": 0.0, "frozen": 40000}
