"""Бізнес-картка альтернативи: проста юніт-економіка з чисел, які вводить команда. Модель чисел не дає."""
from math import ceil

FIELDS = ("price", "unit_cost", "conversion_pct", "ads_pct", "ops_pct", "batch")


def business_card(d: dict) -> dict:
    v = {k: float(d.get(k) or 0) for k in FIELDS}
    if v["price"] <= 0 or v["unit_cost"] < 0 or v["batch"] < 0:
        raise ValueError("Ціна має бути більшою за нуль, собівартість і партія — не від'ємними")
    if any(not 0 <= v[k] <= 100 for k in ("conversion_pct", "ads_pct", "ops_pct")):
        raise ValueError("Відсотки мають бути від 0 до 100")
    margin = v["price"] * (1 - (v["ads_pct"] + v["ops_pct"]) / 100) - v["unit_cost"]
    buyers = 1000 * v["conversion_pct"] / 100
    batch_cost = v["batch"] * v["unit_cost"]
    # партія окупається, коли виручка мінус реклама й операційні витрати покриє її собівартість
    net_price = v["price"] * (1 - (v["ads_pct"] + v["ops_pct"]) / 100)
    return {**v, "computed": {
        "unit_margin": round(margin, 2), "margin_pct": round(100 * margin / v["price"], 1),
        "revenue_per_1000": round(buyers * v["price"], 2), "profit_per_1000": round(buyers * margin, 2),
        "batch_cost": round(batch_cost, 2),
        "break_even_units": ceil(batch_cost / net_price) if net_price > 0 else None,
    }}
