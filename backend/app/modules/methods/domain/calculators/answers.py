"""Перевірка слів: запас міцності, уважність, повтор, власна поправка, стеля рівня за видом твердження."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from statistics import median

from app.modules.methods.domain.calculators.agreement import cohen_kappa
from app.modules.methods.domain.calculators.contrast import fisher_exact
from app.modules.methods.domain.calculators.proportion import wilson_interval
from app.modules.methods.domain.registry import param

EXPERIENCE, CAUSE, FUTURE = "experience", "cause", "future"
KIND_LABELS = {EXPERIENCE: "досвід", CAUSE: "причина", FUTURE: "майбутнє"}
RUNGS = {1: "сказав, що зробить", 2: "розповів, що робив", 3: "показав слід", 4: "обрав між справжніми речами",
         5: "зробив малий крок", 6: "заплатив", 7: "купив удруге"}


def level_ceiling(kind: str, best_rung: int = 0) -> int:
    """Найвищий рівень, якого може сягнути висновок такого виду. best_rung — найвища сходинка пройденого тесту.

    Збіг анкети й інтерв'ю сюди не входить: обидва методи — слова.
    """
    if kind not in KIND_LABELS:
        raise ValueError(f"Вид твердження: {', '.join(KIND_LABELS)}")
    if best_rung >= 6:
        return 4
    if kind == FUTURE:
        return 3 if best_rung >= 3 else 2
    if kind == CAUSE:
        return 3 if best_rung >= 4 else 2
    return 4 if best_rung >= 3 else 3


def intent_margin(promised: int, asked: int, needed_share: float) -> dict:
    """Яка частина обіцянок має справдитися, щоб рішення встояло."""
    if not 0 < needed_share <= 1:
        raise ValueError("Потрібна частка має бути більшою за 0 і не більшою за 1")
    low, high = wilson_interval(promised, asked)
    ratio = needed_share / low if promised and low > 0 else None
    return {"low": low, "high": high, "needed_ratio": ratio, "holds": ratio is not None and ratio <= 1,
            "one_in": int(1 / ratio) if ratio and ratio <= 1 else None}


def removal_margin(people: Sequence[str], keeps_level: Callable[[set[str]], bool], limit: int = 10) -> int:
    """Скільки людей треба прибрати, щоб висновок утратив рівень. Щоразу прибираємо того, чия відсутність шкодить першою."""
    left = set(people)
    for step in range(1, min(limit, len(left)) + 1):
        breaker = next((p for p in sorted(left) if not keeps_level(left - {p})), None)
        if breaker is not None:
            return step
        left.remove(sorted(left)[0])
    return min(limit, len(people)) + 1


def attention_signs(seconds: float | None, median_seconds: float | None, scales: Sequence, contradiction: bool) -> dict:
    """Три ознаки неуважності. Під підозрою, якщо є дві з трьох."""
    fast = seconds is not None and median_seconds is not None and seconds < median_seconds * param("attention_checks", "fast_share")
    flat = len(scales) >= param("attention_checks", "min_scale") and len(set(scales)) == 1
    signs = {"fast": bool(fast), "flat": flat, "contradiction": bool(contradiction)}
    return {"signs": signs, "suspicious": sum(signs.values()) >= param("attention_checks", "signs_needed")}


def median_or_none(xs: Sequence[float]) -> float | None:
    return median(xs) if xs else None


def repeat_agreement(first: Sequence, second: Sequence) -> dict | None:
    """Чи скаже людина те саме вдруге: частка збігів, випадковий збіг і каппа Коена."""
    if len(first) != len(second):
        raise ValueError("Відповіді мають бути парними")
    n = len(first)
    if n < param("repeat_answers", "min_pairs"):
        return None
    observed = sum(a == b for a, b in zip(first, second)) / n
    chance = sum((list(first).count(c) / n) * (list(second).count(c) / n) for c in set(first) | set(second))
    kappa = cohen_kappa(list(first), list(second)) if chance < 1 else None  # усі відповіли однаково: каппа не визначена
    return {"n": n, "observed": observed, "chance": chance, "kappa": kappa}


def question_versions(yes_a: int, n_a: int, yes_b: int, n_b: int) -> dict | None:
    """Чи не винне запитання: різниця двох формулювань за точним тестом Фішера."""
    if min(n_a, n_b) < param("split_ballot", "min_group"):
        return None
    p = fisher_exact(yes_a, n_a, yes_b, n_b)
    return {"share_a": yes_a / n_a, "share_b": yes_b / n_b, "p": p, "differs": p < 0.05}


def own_correction(bought: int, promised: int) -> dict | None:
    """Скільки обіцянок стали покупками. Рахуємо, коли обіцянок досить."""
    if promised < param("own_correction", "min_promises"):
        return None
    low, high = wilson_interval(bought, promised)
    return {"share": bought / promised, "low": low, "high": high, "bought": bought, "promised": promised}
