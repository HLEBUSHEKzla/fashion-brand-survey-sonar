"""А14. Стійкість сигналу: аналіз «без одного» (leave-one-respondent-out).

Проєктні правила Сонара на основі тріангуляції (Carter та ін., 2014,
https://pubmed.ncbi.nlm.nih.gov/25158659/):
- підтримка сигналу — кількість різних респондентів, а не згадок;
- понад половина доказів від одного респондента → сигнал крихкий;
- якщо без когось із респондентів змінюється склад топ-5 → сигнал крихкий.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass

from app.modules.methods.domain.registry import param, threshold

MAX_SINGLE_SHARE: float = threshold("loo_fragility", "max_single_respondent_share")
MIN_RESPONDENTS: int = param("loo_fragility", "min_respondents")
TOP_K: int = param("loo_fragility", "top_k")


@dataclass(frozen=True)
class FragilityResult:
    n_evidence: int
    n_respondents: int
    top_respondent: Hashable | None
    top_share: float
    fragile: bool  # один респондент дав > MAX_SINGLE_SHARE доказів
    survives_each_removal: bool  # без будь-кого лишається ≥ min_respondents
    weakest_removal: Hashable | None  # чиє вилучення найсильніше б'є по сигналу
    reasons: list[str]


def signal_fragility(
    evidence_respondents: Sequence[Hashable],
    min_respondents: int = MIN_RESPONDENTS,
    max_single_share: float = MAX_SINGLE_SHARE,
) -> FragilityResult:
    """Перевірка одного сигналу. На вхід — respondent_id кожного доказу."""
    counts = Counter(evidence_respondents)
    n = len(evidence_respondents)
    reasons: list[str] = []
    if n == 0:
        return FragilityResult(0, 0, None, 0.0, True, False, None, ["Немає жодного доказу."])

    top, top_n = max(counts.items(), key=lambda kv: (kv[1], str(kv[0])))
    share = top_n / n
    fragile = share > max_single_share
    if fragile:
        reasons.append(
            f"Респондент {top} дав {share:.0%} доказів (поріг {max_single_share:.0%}) — сигнал крихкий."
        )
    # Без будь-якого одного респондента лишається на одного менше.
    survives = len(counts) - 1 >= min_respondents
    if not survives:
        reasons.append(
            f"Без одного з {len(counts)} респондентів лишиться менше {min_respondents} — сигнал не переживає вилучення."
        )
    return FragilityResult(n, len(counts), top, share, fragile, survives, top, reasons)


@dataclass(frozen=True)
class TopKStability:
    baseline: list[Hashable]
    changed_by: dict[Hashable, list[Hashable]]  # респондент → сигнали, що випали з топу
    fragile_signals: set[Hashable]

    @property
    def stable(self) -> bool:
        return not self.changed_by


def _top_k(support: Mapping[Hashable, set[Hashable]], k: int) -> list[Hashable]:
    ranked = sorted(support, key=lambda s: (-len(support[s]), str(s)))
    return [s for s in ranked[:k] if support[s]]


def top_k_stability(
    signals: Mapping[Hashable, Sequence[Hashable]], k: int = TOP_K
) -> TopKStability:
    """Топ-k сигналів за кількістю різних респондентів і його зміни без кожного з них.

    `signals`: сигнал → respondent_id його доказів. Сигнал, що хоч раз випадає з
    топ-k (або входить до нього) без одного респондента, отримує позначку «крихкий».
    """
    support = {s: set(r) for s, r in signals.items()}
    baseline = _top_k(support, k)
    respondents = set().union(*support.values()) if support else set()
    changed: dict[Hashable, list[Hashable]] = {}
    fragile: set[Hashable] = set()
    for r in sorted(respondents, key=str):
        reduced = {s: ids - {r} for s, ids in support.items()}
        top = _top_k(reduced, k)
        if set(top) != set(baseline):
            dropped = [s for s in baseline if s not in top]
            changed[r] = dropped
            fragile |= set(dropped) | (set(top) - set(baseline))
    return TopKStability(baseline, changed, fragile)


def top_k_frequency(signals: Mapping[Hashable, Sequence[Hashable]], people: Sequence[Hashable], k: int,
                    n_boot: int = 1000, seed: int = 42) -> dict[Hashable, float]:
    """Як часто сигнал лишається в топ-k, якщо опитати «таку саму» вибірку ще раз (бутстреп по людях)."""
    import numpy as np

    keys = sorted(signals, key=str)
    idx = {p: i for i, p in enumerate(people)}
    m = np.zeros((len(keys), len(people)))
    for i, key in enumerate(keys):
        for p in set(signals[key]):
            m[i, idx[p]] = 1
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(len(people), [1 / len(people)] * len(people), size=n_boot)
    counts = weights @ m.T
    order = np.argsort(-counts + rng.random(counts.shape) * 1e-6, axis=1)[:, :k]
    return {key: float((order == i).any(axis=1).mean()) for i, key in enumerate(keys)}
