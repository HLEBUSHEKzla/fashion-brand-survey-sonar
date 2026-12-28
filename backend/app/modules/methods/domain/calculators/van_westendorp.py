"""А11. Van Westendorp Price Sensitivity Meter.

Джерело: https://en.wikipedia.org/wiki/Van_Westendorp%27s_Price_Sensitivity_Meter

Криві «занадто дешево» і «дешево» інвертуються: частка тих, для кого ціна p
ще не вища за названий поріг (відповідь ≥ p) — спадна крива.
«Дорого» і «занадто дорого» — частка з відповіддю ≤ p, зростаюча крива.

Перетини за ТЗ:
- PMC — «занадто дешево» × «дорого», нижня межа прийнятної ціни;
- PME — «занадто дорого» × «дешево», верхня межа;
- OPP — «занадто дешево» × «занадто дорого»;
- IPP — «дорого» × «дешево».

Криві рахуються на сітці всіх названих цін, перетин — лінійна інтерполяція
між сусідніми точками сітки, де різниця кривих змінює знак. Якщо криві
збігаються на відрізку сітки, перетином вважається його середина.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

CURVES = ("too_cheap", "cheap", "expensive", "too_expensive")
DESCENDING = ("too_cheap", "cheap")


@dataclass(frozen=True)
class PriceCurves:
    prices: list[float]
    curves: dict[str, list[float]]  # назва → частки 0..1 на сітці prices


@dataclass(frozen=True)
class VanWestendorpResult:
    pmc: float | None
    pme: float | None
    opp: float | None
    ipp: float | None
    curves: PriceCurves

    @property
    def acceptable_range(self) -> tuple[float, float] | None:
        """Діапазон прийнятних цін [PMC, PME]."""
        if self.pmc is None or self.pme is None:
            return None
        return self.pmc, self.pme


def cumulative_curves(
    too_cheap: Sequence[float],
    cheap: Sequence[float],
    expensive: Sequence[float],
    too_expensive: Sequence[float],
) -> PriceCurves:
    """Кумулятивні криві на сітці всіх названих цін."""
    answers = {
        "too_cheap": np.asarray(too_cheap, dtype=float),
        "cheap": np.asarray(cheap, dtype=float),
        "expensive": np.asarray(expensive, dtype=float),
        "too_expensive": np.asarray(too_expensive, dtype=float),
    }
    for name, arr in answers.items():
        if arr.size == 0:
            raise ValueError(f"Порожній список цін «{name}»")
    grid = np.unique(np.concatenate(list(answers.values())))
    curves = {}
    for name, arr in answers.items():
        if name in DESCENDING:
            share = (arr[None, :] >= grid[:, None]).mean(axis=1)
        else:
            share = (arr[None, :] <= grid[:, None]).mean(axis=1)
        curves[name] = share.tolist()
    return PriceCurves(grid.tolist(), curves)


def intersection(prices: Sequence[float], falling: Sequence[float], rising: Sequence[float]) -> float | None:
    """Ціна, де спадна крива вперше перетинає зростаючу (лінійна інтерполяція)."""
    diff = np.asarray(falling, dtype=float) - np.asarray(rising, dtype=float)
    x = np.asarray(prices, dtype=float)
    for i in range(len(x)):
        if diff[i] == 0:
            # Криві збігаються на відрізку — беремо його середину.
            j = i
            while j + 1 < len(x) and diff[j + 1] == 0:
                j += 1
            return float((x[i] + x[j]) / 2)
        if i + 1 < len(x) and diff[i] > 0 > diff[i + 1]:
            t = diff[i] / (diff[i] - diff[i + 1])
            return float(x[i] + t * (x[i + 1] - x[i]))
    return None


def van_westendorp(
    too_cheap: Sequence[float],
    cheap: Sequence[float],
    expensive: Sequence[float],
    too_expensive: Sequence[float],
) -> VanWestendorpResult:
    """Чотири точки перетину і діапазон прийнятних цін."""
    pc = cumulative_curves(too_cheap, cheap, expensive, too_expensive)
    c, p = pc.curves, pc.prices
    return VanWestendorpResult(
        pmc=intersection(p, c["too_cheap"], c["expensive"]),
        pme=intersection(p, c["cheap"], c["too_expensive"]),
        opp=intersection(p, c["too_cheap"], c["too_expensive"]),
        ipp=intersection(p, c["cheap"], c["expensive"]),
        curves=pc,
    )
