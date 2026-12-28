"""А1. Змістова валідність плану (CVI).

Джерела: Polit, Beck, Owen, 2007 (https://pubmed.ncbi.nlm.nih.gov/17654487/);
Polit і Beck, 2006 (https://pubmed.ncbi.nlm.nih.gov/16977646/).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import comb

from app.modules.methods.domain.registry import param, threshold

MIN_EXPERTS: int = param("cvi", "min_experts")
I_CVI_MIN: float = threshold("cvi", "i_cvi_min")
S_CVI_AVE_MIN: float = threshold("cvi", "s_cvi_ave_min")


@dataclass(frozen=True)
class ItemCVI:
    n_experts: int
    n_relevant: int
    i_cvi: float
    pc: float
    kappa_star: float
    passed: bool


def _check_ratings(ratings: Sequence[int]) -> None:
    if len(ratings) < MIN_EXPERTS:
        raise ValueError(
            f"Для CVI потрібно щонайменше {MIN_EXPERTS} експерти, отримано {len(ratings)}"
        )
    bad = [r for r in ratings if r not in (1, 2, 3, 4)]
    if bad:
        raise ValueError(f"Оцінки CVI мають бути цілими 1..4, отримано {bad}")


def i_cvi(ratings: Sequence[int]) -> float:
    """I-CVI: частка експертів, які поставили 3 або 4."""
    _check_ratings(ratings)
    return sum(1 for r in ratings if r >= 3) / len(ratings)


def chance_agreement(n_experts: int, n_relevant: int) -> float:
    """Ймовірність випадкової згоди: pc = C(N, A) · 0.5^N."""
    return comb(n_experts, n_relevant) * 0.5**n_experts


def modified_kappa(ratings: Sequence[int]) -> float:
    """Модифікована каппа: k* = (I-CVI − pc) / (1 − pc)."""
    return item_cvi(ratings).kappa_star


def item_cvi(ratings: Sequence[int], i_cvi_min: float = I_CVI_MIN) -> ItemCVI:
    """Повний розрахунок для одного питання з вердиктом за порогом I-CVI."""
    value = i_cvi(ratings)
    n = len(ratings)
    a = sum(1 for r in ratings if r >= 3)
    pc = chance_agreement(n, a)
    kappa = (value - pc) / (1 - pc)
    return ItemCVI(n, a, value, pc, kappa, value >= i_cvi_min)


def s_cvi_ave(items: Sequence[Sequence[int]]) -> float:
    """S-CVI/Ave: середнє I-CVI по всіх питаннях плану."""
    if not items:
        raise ValueError("Немає питань для S-CVI/Ave")
    return sum(i_cvi(r) for r in items) / len(items)


@dataclass(frozen=True)
class PlanCVI:
    items: list[ItemCVI]
    s_cvi_ave: float
    passed: bool
    method: str = "S-CVI/Ave"  # Polit і Beck (2006): завжди вказувати спосіб


def plan_cvi(
    items: Sequence[Sequence[int]],
    i_cvi_min: float = I_CVI_MIN,
    s_cvi_ave_min: float = S_CVI_AVE_MIN,
) -> PlanCVI:
    """Вердикт по плану: I-CVI кожного питання і S-CVI/Ave з порогом реєстру."""
    rows = [item_cvi(r, i_cvi_min) for r in items]
    ave = s_cvi_ave(items)
    return PlanCVI(rows, ave, ave >= s_cvi_ave_min)
