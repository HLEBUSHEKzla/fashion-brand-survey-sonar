"""А4. Надійність кодування: каппа Коена і альфа Кріппендорфа (номінальна).

Джерела: Hayes і Krippendorff, 2007
(https://www.asc.upenn.edu/sites/default/files/2021-03/Answering%20the%20Call%20for%20a%20Standard%20Reliability%20Measure%20for%20Coding%20Data.pdf);
O'Connor і Joffe, 2020 (https://doi.org/10.1177/1609406919899220);
шкала Landis і Koch, 1977.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Sequence

from app.modules.methods.domain.registry import threshold

KAPPA_RECODE_BELOW: float = threshold("intercoder_kappa", "recode_below")


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    """Каппа Коена для двох кодувальників, номінальні мітки.

    κ = (p_o − p_e) / (1 − p_e), p_e = Σ_k p_1k · p_2k.
    Якщо обидва завжди ставлять ту саму одну мітку (p_e = 1), повертає 1.0.
    """
    if len(a) != len(b):
        raise ValueError("Кодувальники оцінили різну кількість одиниць")
    n = len(a)
    if n == 0:
        raise ValueError("Немає одиниць для каппи")
    p_o = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / n**2
    if p_e == 1:
        return 1.0
    return (p_o - p_e) / (1 - p_e)


def krippendorff_alpha_nominal(units: Sequence[Sequence[Hashable | None]]) -> float:
    """Альфа Кріппендорфа для номінальних даних.

    `units` — список одиниць; у кожній — мітки від кожного кодувальника,
    None означає пропуск. Одиниці з менш ніж двома мітками не враховуються.
    α = 1 − D_o / D_e, розрахунок через матрицю збігів.
    """
    coincidence: Counter[tuple[Hashable, Hashable]] = Counter()
    for unit in units:
        values = [v for v in unit if v is not None]
        m = len(values)
        if m < 2:
            continue
        counts = Counter(values)
        for c in counts:
            for k in counts:
                pairs = counts[c] * (counts[k] - 1) if c == k else counts[c] * counts[k]
                coincidence[(c, k)] += pairs / (m - 1)

    n_c: Counter[Hashable] = Counter()
    for (c, _), v in coincidence.items():
        n_c[c] += v
    n = sum(n_c.values())
    if n == 0:
        raise ValueError("Немає одиниць з двома і більше мітками")

    d_o = sum(v for (c, k), v in coincidence.items() if c != k) / n
    d_e = (n * n - sum(x * x for x in n_c.values())) / (n * (n - 1))
    if d_e == 0:
        return 1.0
    return 1 - d_o / d_e


def landis_koch_band(k: float) -> str:
    """Словесна оцінка згоди за шкалою Landis і Koch (1977).

    Межі смуг 0,21 / 0,41 / 0,61 / 0,81, щоб «суттєва» збігалася з порогом реєстру.
    """
    if k < 0:
        return "погана"
    if k < 0.21:
        return "незначна"
    if k < 0.41:
        return "слабка"
    if k < 0.61:
        return "помірна"
    if k < 0.81:
        return "суттєва"
    return "майже повна"


def needs_recode(k: float, recode_below: float = KAPPA_RECODE_BELOW) -> bool:
    """Код зі згодою нижче порогу реєстру повертається на переписування визначення."""
    return k < recode_below
