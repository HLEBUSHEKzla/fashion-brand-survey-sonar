"""А8. Модель Кано.

Джерело: Berger та ін., 1993
(https://www.walden-family.com/public/cqm-journal/2-4-Whole-Issue.pdf).

Відповіді: like («подобається»), must_be («так і має бути»), neutral («байдуже»),
live_with («можу змиритися»), dislike («не подобається»).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.modules.methods.domain.calculators.bootstrap import bootstrap_ci
from app.modules.methods.domain.registry import param, threshold

Answer = Literal["like", "must_be", "neutral", "live_with", "dislike"]
Category = Literal["A", "O", "M", "I", "R", "Q"]

ANSWERS: tuple[str, ...] = ("like", "must_be", "neutral", "live_with", "dislike")
CATEGORIES: tuple[str, ...] = ("A", "O", "M", "I", "R", "Q")
CATEGORY_NAMES = {
    "A": "приваблива",
    "O": "лінійна",
    "M": "обов'язкова",
    "I": "байдужа",
    "R": "зворотна",
    "Q": "сумнівна відповідь",
}

# Рядок — функціональне питання («якщо є»), стовпець — дисфункціональне («якщо немає»).
EVALUATION_TABLE: dict[str, dict[str, str]] = {
    "like": dict(zip(ANSWERS, "Q A A A O".split())),
    "must_be": dict(zip(ANSWERS, "R I I I M".split())),
    "neutral": dict(zip(ANSWERS, "R I I I M".split())),
    "live_with": dict(zip(ANSWERS, "R I I I M".split())),
    "dislike": dict(zip(ANSWERS, "R R R R Q".split())),
}

REVIEW_SHARE_QR: float = threshold("kano", "review_share_qr")


def kano_category(functional: str, dysfunctional: str) -> str:
    """Категорія за таблицею оцінювання Berger та ін. (1993)."""
    try:
        return EVALUATION_TABLE[functional][dysfunctional]
    except KeyError:
        raise ValueError(
            f"Невідома відповідь Кано: ({functional!r}, {dysfunctional!r}); допустимі {ANSWERS}"
        ) from None


def classify_respondents(pairs: Sequence[tuple[str, str]]) -> list[str]:
    """Категорія для кожного респондента: пари (функціональне, дисфункціональне)."""
    return [kano_category(f, d) for f, d in pairs]


def category_counts(categories: Sequence[str]) -> dict[str, int]:
    """Кількість кожної з шести категорій (нулі теж є в результаті)."""
    counts = Counter(categories)
    unknown = set(counts) - set(CATEGORIES)
    if unknown:
        raise ValueError(f"Невідомі категорії Кано: {sorted(unknown)}")
    return {c: counts.get(c, 0) for c in CATEGORIES}


def satisfaction_coefficients(counts: dict[str, int]) -> tuple[float, float]:
    """CS+ = (A+O)/(A+O+M+I), CS− = −(O+M)/(A+O+M+I)."""
    a, o, m, i = (counts.get(k, 0) for k in "AOMI")
    total = a + o + m + i
    if total == 0:
        raise ValueError("Немає жодної відповіді категорій A/O/M/I")
    return (a + o) / total, -(o + m) / total


def dominant_category(counts: dict[str, int]) -> tuple[str | None, bool]:
    """Найчастіша категорія, зокрема R і Q. Повертає (категорія, чи є нічия).

    Нічия розв'язується за Berger та ін., 1993: M > O > A > I. Якщо переважає R, люди хочуть
    протилежного, а якщо Q — питання не зрозуміли; приховувати це за «байдуже» не можна.
    """
    top = max((counts.get(k, 0) for k in "MOAIRQ"), default=0)
    if top == 0:
        return None, False
    leaders = [k for k in "MOAIRQ" if counts.get(k, 0) == top]
    return leaders[0], len(leaders) > 1


def fong_significant(counts: dict[str, int]) -> bool:
    """Тест Fong: чи відрізняється найчастіша категорія від другої (рівень 90%).

    |a − b| ≥ 1,65·√((a + b)(2n − a − b) / 2n).
    """
    n = sum(counts.values())
    a, b = sorted(counts.values(), reverse=True)[:2]
    return n > 0 and abs(a - b) >= 1.65 * (((a + b) * (2 * n - a - b)) / (2 * n)) ** 0.5


@dataclass(frozen=True)
class KanoResult:
    n: int
    counts: dict[str, int]
    category: str | None
    tie: bool
    cs_plus: float
    cs_minus: float
    cs_plus_ci: tuple[float, float]
    cs_minus_ci: tuple[float, float]
    qr_share: float
    significant: bool  # чи відрізняється перша категорія від другої
    needs_review: bool  # велика частка Q+R: атрибут на перегляд, а не в пріоритети


def analyze_attribute(
    pairs: Sequence[tuple[str, str]],
    review_share_qr: float = REVIEW_SHARE_QR,
    n_boot: int = param("kano", "n_boot"),
    seed: int = param("kano", "seed"),
    ci: float = param("kano", "ci"),
) -> KanoResult:
    """Повний аналіз атрибута: категорії, CS+/CS− з бутстреп-CI, позначка перегляду."""
    cats = classify_respondents(pairs)
    counts = category_counts(cats)
    cs_plus, cs_minus = satisfaction_coefficients(counts)
    category, tie = dominant_category(counts)
    n = len(cats)
    qr_share = (counts["Q"] + counts["R"]) / n

    codes = np.array([CATEGORIES.index(c) for c in cats])

    def _coef(idx: np.ndarray, which: int) -> float:
        sample = np.bincount(codes[idx], minlength=6)
        a, o, m, i = sample[:4]
        total = a + o + m + i
        if total == 0:
            return 0.0
        return (a + o) / total if which == 0 else -(o + m) / total

    plus_ci = bootstrap_ci(n, lambda idx: _coef(idx, 0), n_boot, seed, ci)
    minus_ci = bootstrap_ci(n, lambda idx: _coef(idx, 1), n_boot, seed, ci)
    return KanoResult(
        n=n,
        counts=counts,
        category=category,
        tie=tie,
        cs_plus=cs_plus,
        cs_minus=cs_minus,
        cs_plus_ci=plus_ci,
        cs_minus_ci=minus_ci,
        qr_share=qr_share,
        significant=fong_significant(counts),
        needs_review=qr_share >= review_share_qr or category in ("R", "Q"),
    )
