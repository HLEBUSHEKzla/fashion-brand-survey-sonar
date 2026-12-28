"""Рівні доказовості (ТЗ: «Рівні доказовості», А14).

Рівень виставляє код, а не модель. Правила:
1. Гіпотеза — один респондент, менше трьох або лише думка команди,
   база знань чи інтернет.
2. Сигнал — ≥3 незалежні респонденти і сигнал не крихкий.
3. Підтверджено — тріангуляція: ≥2 типи даних респондентів (форма, інтерв'ю,
   розшифровка, кількісна анкета), у кожному щонайменше двоє незалежних людей. Цитата з незвіреної розшифровки не може
   бути єдиною опорою: такі докази не рахуються в тріангуляцію.
4. Перевірено поведінкою — є поведінкові дані (передзамовлення, кліки,
   лист очікування). Анкета другої хвилі — не поведінка, а ще один тип даних.
Відповіді на навідні питання (weak) показуються, але в рівень не рахуються.
Протидокази: чверть і більше від усіх людей, які висловились, знижують рівень на один;
половина і більше — висновок спірний, рівень «гіпотеза» за будь-яких інших умов.
Інтерв'ю і розшифровка — один метод (розмова), тому одне одного не підтверджують.
Вага — кількість незалежних людей, а не згадок.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from enum import IntEnum

from app.modules.methods.domain.calculators.fragility import signal_fragility
from app.modules.methods.domain.registry import param, threshold

SIGNAL_MIN_RESPONDENTS: int = param("evidence_levels", "signal_min_respondents")
TRIANGULATION_MIN_TYPES: int = param("evidence_levels", "triangulation_min_source_types")
TRIANGULATION_MIN_PER_TYPE: int = param("evidence_levels", "triangulation_min_per_type")
COUNTER_SHARE: float = threshold("evidence_levels", "counter_evidence_share")
DISPUTED_SHARE: float = threshold("evidence_levels", "disputed_share")
METHOD_OF = {"interview": "розмова", "transcript": "розмова", "form": "форма", "survey": "анкета"}

# Дані респондентів: якісні й кількісні.
QUALITATIVE = frozenset({"interview", "transcript", "form"})
QUANTITATIVE = frozenset({"survey"})
RESPONDENT_SOURCES = QUALITATIVE | QUANTITATIVE
BEHAVIOR = frozenset({"behavior"})
# Не голос респондентів: найнижча вага, сигнал з них не будується.
NON_RESPONDENT = frozenset({"team", "knowledge_base", "web"})
SOURCE_TYPES = RESPONDENT_SOURCES | BEHAVIOR | NON_RESPONDENT


class EvidenceLevel(IntEnum):
    HYPOTHESIS = 1
    SIGNAL = 2
    CONFIRMED = 3
    BEHAVIOR_VERIFIED = 4

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    EvidenceLevel.HYPOTHESIS: "гіпотеза",
    EvidenceLevel.SIGNAL: "сигнал",
    EvidenceLevel.CONFIRMED: "підтверджено",
    EvidenceLevel.BEHAVIOR_VERIFIED: "перевірено поведінкою",
}


@dataclass(frozen=True)
class Evidence:
    """Один доказ сигналу.

    source_type: interview | transcript | form | survey | behavior | team | knowledge_base | web.
    verified: для transcript — позначка «звірено з аудіо»; для інших не впливає.
    supports: False — протидоказ (суперечливий випадок).
    weak: відповідь на навідне питання, яка сама по собі нічого не доводить.
    """

    source_type: str
    respondent_id: Hashable | None = None
    verified: bool = True
    supports: bool = True
    weak: bool = False

    def __post_init__(self) -> None:
        if self.source_type not in SOURCE_TYPES:
            raise ValueError(f"Невідомий тип джерела «{self.source_type}»; допустимі {sorted(SOURCE_TYPES)}")


@dataclass(frozen=True)
class EvidenceAssessment:
    level: EvidenceLevel
    reasons: list[str]
    n_respondents: int
    source_types: list[str]
    fragile: bool
    counter_share: float

    @property
    def label(self) -> str:
        return self.level.label


def _units(items: Sequence[Evidence]) -> set[Hashable]:
    """Незалежні одиниці: респондент рахується раз, доказ без респондента — окремо."""
    return {e.respondent_id if e.respondent_id is not None else ("item", i) for i, e in enumerate(items)}


def evidence_level(
    evidence: Sequence[Evidence],
    loo_fragile: bool = False,
    signal_min_respondents: int = SIGNAL_MIN_RESPONDENTS,
    triangulation_min_types: int = TRIANGULATION_MIN_TYPES,
    counter_share_threshold: float = COUNTER_SHARE,
) -> EvidenceAssessment:
    """Рівень доказовості сигналу і причини українською.

    loo_fragile — результат перевірки топ-5 «без одного» (top_k_stability).
    """
    weak = [e for e in evidence if e.supports and e.weak]
    support = [e for e in evidence if e.supports and not e.weak]
    counter = [e for e in evidence if not e.supports]
    reasons: list[str] = []

    resp = [e for e in support if e.source_type in RESPONDENT_SOURCES and e.respondent_id is not None]
    respondents = {e.respondent_id for e in resp}
    n_resp = len(respondents)
    types = sorted({e.source_type for e in resp})
    behavior = [e for e in support if e.source_type in BEHAVIOR]

    fr = signal_fragility([e.respondent_id for e in resp])
    # Рівень знижуємо, лише якщо без найактивнішої людини прихильників стає замало.
    # Коли решта й без неї утворює сигнал, її багатослівність — застереження, а не причина відкинути інших.
    dominated = fr.fragile and not fr.survives_each_removal
    fragile = (dominated and n_resp > 0) or loo_fragile

    # Базовий рівень за даними респондентів.
    if n_resp == 0:
        level = EvidenceLevel.HYPOTHESIS
        if support:
            reasons.append("Немає жодного респондента: лише думка команди, база знань чи інтернет.")
        else:
            reasons.append("Немає жодного доказу на підтримку.")
    elif n_resp < signal_min_respondents:
        level = EvidenceLevel.HYPOTHESIS
        reasons.append(f"Незалежних респондентів {n_resp}, для сигналу потрібно ≥ {signal_min_respondents}.")
    elif fragile:
        level = EvidenceLevel.HYPOTHESIS
        reasons.extend(fr.reasons if dominated else [])
        if loo_fragile:
            reasons.append("Без одного з респондентів змінюється топ-5 пріоритетів — сигнал крихкий.")
        reasons.append("Крихкий сигнал іде в план другої хвилі, а не в рекомендації.")
    else:
        level = EvidenceLevel.SIGNAL
        reasons.append(f"Незалежних респондентів: {n_resp}, сигнал тримається без будь-кого з них." if fr.survives_each_removal
                       else f"Незалежних респондентів: {n_resp}. Без одного з них доказів стане замало.")
        if fr.fragile:
            reasons.append(f"Застереження: {fr.top_share:.0%} цитат дала одна людина ({fr.top_respondent}).")
        solid = [e for e in resp if not (e.source_type == "transcript" and not e.verified)]
        per_type: dict[str, set[Hashable]] = {}
        for e in solid:
            per_type.setdefault(METHOD_OF[e.source_type], set()).add(e.respondent_id)
        solid_types = sorted(t for t, r in per_type.items() if len(r) >= TRIANGULATION_MIN_PER_TYPE)
        people = set().union(*(per_type[t] for t in solid_types)) if solid_types else set()
        if len(solid_types) >= triangulation_min_types and len(people) >= len(solid_types) * TRIANGULATION_MIN_PER_TYPE:
            level = EvidenceLevel.CONFIRMED
            mixed = "анкета" in solid_types
            kind = "якісні й кількісні дані" if mixed else "типи даних"
            reasons.append(f"Тріангуляція: {kind} збігаються ({', '.join(solid_types)}).")
        elif len(per_type) >= triangulation_min_types:
            reasons.append(
                f"Другий тип даних тримається на одній людині; для тріангуляції потрібно щонайменше "
                f"{TRIANGULATION_MIN_PER_TYPE} у кожному типі."
            )
        elif len({METHOD_OF[t] for t in types}) >= triangulation_min_types:
            reasons.append(
                "Тріангуляція тримається лише на незвіреній розшифровці — "
                "вона не може бути єдиною опорою «підтверджено»."
            )
        else:
            reasons.append(f"Лише один метод збору ({METHOD_OF[types[0]]}), тріангуляції немає.")

    if behavior:
        level = EvidenceLevel.BEHAVIOR_VERIFIED
        reasons.append(f"Є поведінкові дані ({len(behavior)}): передзамовлення, кліки або лист очікування.")

    # Протидокази: рахуємо незалежні одиниці, а не згадки.
    support_units = _units(support)
    counter_units = _units(counter)
    counter_share = len(counter_units) / len(support_units | counter_units) if (support_units or counter_units) else 0.0
    if counter_units and counter_share >= DISPUTED_SHARE - 1e-12:
        level = EvidenceLevel.HYPOTHESIS
        reasons.append(f"Спірно: проти {len(counter_units)}, за {len(support_units)}. Висновок не можна вважати сигналом.")
    elif counter_units and counter_share >= counter_share_threshold - 1e-12:
        if level > EvidenceLevel.HYPOTHESIS:
            level = EvidenceLevel(level - 1)
            reasons.append(f"Проти {len(counter_units)}, за {len(support_units)}: рівень знижено на один.")
        else:
            reasons.append(f"Є протидокази ({len(counter_units)}); нижче за гіпотезу рівня немає.")

    if weak:
        reasons.append(f"Відповідей на навідні питання: {len(weak)}. Їх показано, але в рівень не враховано.")

    no_respondents = [e for e in support if e.source_type in NON_RESPONDENT]
    if no_respondents and n_resp:
        reasons.append("Дані команди, бази знань та інтернету показано як контекст і в рівень не враховано.")

    return EvidenceAssessment(level, reasons, n_resp, types, fragile, counter_share)


def count_by_source(evidence: Sequence[Evidence]) -> dict[str, int]:
    """Кількість незалежних респондентів за типом джерела (для картки сигналу)."""
    per_type: dict[str, set[Hashable]] = {}
    for e in evidence:
        if e.supports and e.respondent_id is not None:
            per_type.setdefault(e.source_type, set()).add(e.respondent_id)
    return {k: len(v) for k, v in sorted(per_type.items())}
