"""А9. Opportunity score (Outcome-Driven Innovation).

Джерела: Strategyn (https://strategyn.com/quantify-your-customers-unmet-needs);
Ulwick, What Customers Want, 2005.

Imp і Sat — частки респондентів з оцінками 4–5 на шкалі 1–5 (top-two-box), × 10.
За замовчуванням Opp = Imp + max(Imp − Sat, 0) — позначка «звірити з Ulwick 2005».
Варіант Strategyn без обмеження: Opp = Imp + (Imp − Sat).
Фіксованих меж «велика можливість» немає: потреби лише ранжуються з CI.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.modules.methods.domain.calculators.bootstrap import bootstrap_ci
from app.modules.methods.domain.registry import param

TOP_BOX: tuple[int, ...] = tuple(param("opportunity_odi", "top_box"))
SCALE: tuple[int, ...] = tuple(param("opportunity_odi", "scale"))
SCALE_OUT: int = param("opportunity_odi", "scale_out")


def top_box_score(ratings: Sequence[int]) -> float:
    """Частка оцінок 4–5 серед усіх, у шкалі 0–10."""
    if not ratings:
        raise ValueError("Немає оцінок")
    bad = [r for r in ratings if r not in SCALE]
    if bad:
        raise ValueError(f"Оцінки мають бути в шкалі {SCALE}, отримано {bad}")
    return sum(1 for r in ratings if r in TOP_BOX) / len(ratings) * SCALE_OUT


def opportunity(imp: float, sat: float, capped: bool = True) -> float:
    """Opp = Imp + max(Imp − Sat, 0); при capped=False — Imp + (Imp − Sat)."""
    gap = imp - sat
    return imp + (max(gap, 0.0) if capped else gap)


@dataclass(frozen=True)
class OpportunityResult:
    n: int
    importance: float
    satisfaction: float
    opportunity: float
    opportunity_uncapped: float
    ci: tuple[float, float]  # CI для варіанта за замовчуванням
    variant: str = "capped"
    verify_note: str = "Формулу з max звірити з Ulwick 2005."


def opportunity_from_ratings(
    importance: Sequence[int],
    satisfaction: Sequence[int],
    capped: bool = True,
    n_boot: int = param("opportunity_odi", "n_boot"),
    seed: int = param("opportunity_odi", "seed"),
    ci: float = param("opportunity_odi", "ci"),
) -> OpportunityResult:
    """Opportunity для однієї потреби. Оцінки парні: i-й респондент дав обидві."""
    if len(importance) != len(satisfaction):
        raise ValueError("Оцінки важливості й задоволеності мають бути від тих самих респондентів")
    imp = top_box_score(importance)
    sat = top_box_score(satisfaction)
    imp_top = np.isin(np.asarray(importance), TOP_BOX)
    sat_top = np.isin(np.asarray(satisfaction), TOP_BOX)

    def _stat(idx: np.ndarray) -> float:
        return opportunity(imp_top[idx].mean() * SCALE_OUT, sat_top[idx].mean() * SCALE_OUT, capped)

    low, high = bootstrap_ci(len(importance), _stat, n_boot, seed, ci)
    return OpportunityResult(
        n=len(importance),
        importance=imp,
        satisfaction=sat,
        opportunity=opportunity(imp, sat, True),
        opportunity_uncapped=opportunity(imp, sat, False),
        ci=(low, high),
        variant="capped" if capped else "uncapped",
    )


def rank_opportunities(
    needs: dict[str, tuple[Sequence[int], Sequence[int]]], capped: bool = True
) -> list[tuple[str, OpportunityResult]]:
    """Ранжування потреб за Opp (спадання). needs: id → (важливість, задоволеність)."""
    results = [(k, opportunity_from_ratings(i, s, capped)) for k, (i, s) in needs.items()]
    key = (lambda r: r[1].opportunity) if capped else (lambda r: r[1].opportunity_uncapped)
    return sorted(results, key=lambda r: (-key(r), r[0]))
