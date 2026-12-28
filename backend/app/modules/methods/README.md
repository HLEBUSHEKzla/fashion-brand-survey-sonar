# Модуль `methods`

## Призначення

Реєстр методик аналізу і чисті обчислювальні функції до них. Числа рахує код опублікованим методом або позначеним проєктним правилом, а не оцінка моделі «на око» (ТЗ: «Методи аналізу», «Алгоритми і формули з першоджерел», «Лише методики з реєстру»).

- Методики, пороги й параметри за замовчуванням записані в `domain/registry.py`. Калькулятори беруть значення за замовчуванням саме звідти.
- `get_method(id)` на невідомий id кидає `KeyError`: агент не може рахувати методикою поза реєстром і передає питання людині.
- `verified=False` означає «звірити»: значення взяте з вторинних джерел. Зараз так позначені `cvi` та `opportunity_odi`.
- Версія реєстру `REGISTRY_VERSION` = `2026-12-28`.
- Рівень доказовості сигналу виставляє код (`evidence_level`), а не модель.

Методики, де основну роботу робить LLM (QAS-99, кодування, теми, скептик, зовнішній погляд, JTBD), є в реєстрі з джерелами й параметрами; тут для них лише детерміновані перевірки (дослівність цитат, faithfulness). Таблиць у модуля немає.

## Сутності

| Сутність | Поля | Де |
| --- | --- | --- |
| `Method` | `method_id`, `name`, `purpose`, `source_title`, `source_url`, `params: dict`, `thresholds: dict`, `verified: bool`, `version`, `notes` | `domain/entities.py` |
| `SourceRef` | `title`, `url` | `domain/entities.py` |
| `Evidence` | `source_type` (interview, transcript, form, survey, behavior, team, knowledge_base, web), `respondent_id`, `verified` (розшифровку звірено з аудіо), `supports` (False — протидоказ), `weak` (відповідь на навідне питання) | `domain/calculators/evidence.py` |
| `EvidenceLevel` | `HYPOTHESIS=1`, `SIGNAL=2`, `CONFIRMED=3`, `BEHAVIOR_VERIFIED=4`, `.label` українською | там само |

Результати калькуляторів — незмінні dataclass: `ItemCVI`, `PlanCVI`, `SaturationResult`, `KanoResult`, `OpportunityResult`, `MaxDiffScore`, `VanWestendorpResult`, `FragilityResult`, `TopKStability`, `EvidenceAssessment`, `Concern`.

## Реєстр

| id | ТЗ | Джерело | Пороги / параметри |
| --- | --- | --- | --- |
| `cvi` | А1 | [Polit, Beck, Owen, 2007](https://pubmed.ncbi.nlm.nih.gov/17654487/) | I-CVI ≥ 0,78 при ≥3 експертах; S-CVI/Ave ≥ 0,90 (звірити) |
| `qas99` | А2 | [QAS-99](https://cybercemetery.unt.edu/archive/oilspill/20121017060645/http:/appliedresearch.cancer.gov/areas/cognitive/qas99.pdf) | 8 кроків, обов'язковий дослівний фрагмент |
| `coding_verbatim` | А3 | [LLM-in-the-loop](https://arxiv.org/pdf/2310.15100) | цитата — підрядок фрагмента; 2 додаткові прогони |
| `intercoder_kappa` | А4 | [O'Connor і Joffe, 2020](https://doi.org/10.1177/1609406919899220) | переписати код при κ < 0,61 |
| `krippendorff_alpha` | А4 | [Hayes і Krippendorff, 2007](https://www.asc.upenn.edu/sites/default/files/2021-03/Answering%20the%20Call%20for%20a%20Standard%20Reliability%20Measure%20for%20Coding%20Data.pdf) | номінальна; < 0,61 — переписати |
| `saturation_guest2020` | А5 | [Guest, Namey, Chen, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7200005) | база 4, серія 2, поріг ≤ 5%. `analysis` показує усереднену криву і не оголошує насичення |
| `themes_reflexive_ta` | А6 | [Braun і Clarke, 2006](https://en.wikipedia.org/wiki/Thematic_analysis) | тематичний аналіз з кодбуком; NMF проти 95-го перцентиля випадкових наборів (проєктне рішення) |
| `laddering` | А7 | [Reynolds і Gutman, 1988](https://is.muni.cz/el/1456/jaro2013/MPH_MVPS/39278324/LadderingTheoy_original.pdf) | cutoff 1–5, один внесок респондента |
| `kano` | А8 | [Berger та ін., 1993](https://www.walden-family.com/public/cqm-journal/2-4-Whole-Issue.pdf) | частка Q+R ≥ 0,20 → перегляд (проєктне рішення) |
| `opportunity_odi` | А9 | [Strategyn](https://strategyn.com/quantify-your-customers-unmet-needs); Ulwick 2005 | top-two-box × 10; варіант з max (звірити) |
| `maxdiff_counts` | А10 | [Sawtooth](https://sawtoothsoftware.com/help/discover/analysis/maxdiff/maxdiff-scores) | бал −100..100 |
| `hypothesis_criteria` | — | [Nosek та ін., 2018](https://doi.org/10.1073/pnas.1708274114) | критерій гіпотези, перевірений кодом, тризначна логіка |
| `group_contrast` | — | [Fisher, 1922](https://en.wikipedia.org/wiki/Fisher%27s_exact_test); [Benjamini, Hochberg, 1995](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x) | p, q для різниці між групами |
| `van_westendorp` | А11 | [PSM](https://en.wikipedia.org/wiki/Van_Westendorp%27s_Price_Sensitivity_Meter) | PMC, PME, OPP, IPP |
| `semantic_differential` | А12 | [Osgood та ін., 1957](https://en.wikipedia.org/wiki/Semantic_differential) | однакові пари й шкала |
| `hybrid_rrf` | А13 | [Cormack та ін., 2009](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf) | k = 60, після MVP |
| `loo_fragility` | А14 | [Carter та ін., 2014](https://pubmed.ncbi.nlm.nih.gov/25158659/) | > 50% доказів від одного: крихкий; топ-5 (проєктні правила) |
| `evidence_levels` | А14 | там само; Lincoln і Guba, 1985 | сигнал ≥ 3 людей; ≥ 2 методи по ≥ 2 людини; протидокази ≥ 0,25 і ≥ 0,5 (проєктні рішення) |
| `cove_skeptic` | А15 | [Chain-of-Verification](https://arxiv.org/abs/2309.11495) | три вердикти, інша модель, `swap_positions` (у коді `strategy` обмін позицій не реалізовано) |
| `reference_class` | А16 | [Kahneman і Lovallo, 1993](https://pubsonline.informs.org/doi/10.1287/mnsc.39.1.17) | розподіл класу, ефект діапазоном |
| `ragas_faithfulness` | А17 | [RAGAS](https://arxiv.org/abs/2309.15217) | F = підтверджені / усі |
| `jtbd` | — | [Ulwick, ODI](https://en.wikipedia.org/wiki/Outcome-Driven_Innovation) | формат бажаного результату |
| `noise_threshold` | — | [біноміальний розподіл](https://en.wikipedia.org/wiki/Binomial_distribution) | частка хибних кодів 0,05 (припущення), α = 0,05; проєктне правило |
| `cerqual_confidence` | — | [Lewin та ін., 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5791047/) | 4 рівні довіри; пристосування до одного дослідження є проєктним рішенням |
| `wilson_interval` | — | [Brown, Cai, DasGupta, 2001](https://doi.org/10.1214/ss/1009213286); Wilson, 1927 | 95% |
| `code_self_check` | — | [самоперевірка міток, 2025](https://arxiv.org/abs/2511.09785) | на даних Сонара ефект не міряли |

## Публічний API (`api.py`)

```python
# реєстр
get_method(method_id: str) -> Method                      # KeyError, якщо методики немає
list_methods() -> list[Method]
REGISTRY_VERSION: str

# А1 CVI
i_cvi(ratings: Sequence[int]) -> float                    # ValueError, якщо експертів < 3
chance_agreement(n_experts: int, n_relevant: int) -> float
modified_kappa(ratings: Sequence[int]) -> float
item_cvi(ratings, i_cvi_min=0.78) -> ItemCVI
s_cvi_ave(items: Sequence[Sequence[int]]) -> float
plan_cvi(items, i_cvi_min=0.78, s_cvi_ave_min=0.90) -> PlanCVI

# А2–А3 дослівні цитати
normalize_text(text: str) -> str
is_verbatim(quote: str, text: str, case_sensitive=True) -> bool

# А4 надійність
cohen_kappa(a: Sequence, b: Sequence) -> float
krippendorff_alpha_nominal(units: Sequence[Sequence[label | None]]) -> float
landis_koch_band(k: float) -> str
needs_recode(k: float, recode_below=0.61) -> bool

# А5 насичення
guest_saturation(interviews: Sequence[int] | Sequence[set], base=4, run=2, new_info_max=0.05) -> SaturationResult
new_codes_per_interview(codes: Sequence[set]) -> list[int]

# А7 laddering
implication_matrix(ladders: Sequence[Ladder]) -> dict[tuple[str, str], Link]
value_map(matrix, cutoff: int, count="direct") -> list[Link]
value_maps(ladders, cutoffs=[1..5], count="direct") -> dict[int, list[Link]]

# А8 Кано
kano_category(functional: str, dysfunctional: str) -> str
classify_respondents(pairs: Sequence[tuple[str, str]]) -> list[str]
category_counts(categories: Sequence[str]) -> dict[str, int]
satisfaction_coefficients(counts: dict[str, int]) -> tuple[float, float]   # (CS+, CS−)
dominant_category(counts) -> tuple[str | None, bool]                       # (категорія, нічия)
analyze_attribute(pairs, review_share_qr=0.20, n_boot=2000, seed=42, ci=0.95) -> KanoResult

# А9 Opportunity
top_box_score(ratings: Sequence[int]) -> float
opportunity(imp: float, sat: float, capped=True) -> float
opportunity_from_ratings(importance, satisfaction, capped=True, n_boot=2000, seed=42, ci=0.95) -> OpportunityResult
rank_opportunities(needs: dict[str, tuple[Sequence[int], Sequence[int]]], capped=True) -> list[tuple[str, OpportunityResult]]
bootstrap_ci(n: int, statistic, n_boot=2000, seed=42, ci=0.95) -> tuple[float, float]

# А10 MaxDiff
maxdiff_counts(tasks: Sequence[MaxDiffTask]) -> list[MaxDiffScore]

# А11 Van Westendorp
cumulative_curves(too_cheap, cheap, expensive, too_expensive) -> PriceCurves
van_westendorp(too_cheap, cheap, expensive, too_expensive) -> VanWestendorpResult  # .acceptable_range

# А12 семантичний диференціал
mean_profile(ratings: Sequence[Mapping[str, float]]) -> dict[str, float]
osgood_d(x, y) -> float
rank_by_distance(target: Mapping[str, float], candidates: Mapping[str, Mapping[str, float]]) -> list[tuple[str, float]]

# А14 стійкість і рівні доказовості
top_k_frequency(signals, people, k, n_boot=1000, seed=42) -> dict[signal_id, float]
wilson_interval(k: int, n: int, z=1.96) -> tuple[float, float]
min_supporters(n: int, fp=0.05, alpha=0.05) -> int
paired_p_value(only_a: int, only_b: int) -> float
confidence(concerns: list[Concern]) -> str                # Concern(component, serious, reason)
signal_fragility(evidence_respondents: Sequence, min_respondents=3, max_single_share=0.5) -> FragilityResult
top_k_stability(signals: Mapping[signal_id, Sequence[respondent_id]], k=5) -> TopKStability
evidence_level(evidence: Sequence[Evidence], loo_fragile=False, ...) -> EvidenceAssessment
count_by_source(evidence: Sequence[Evidence]) -> dict[str, int]

# А17 faithfulness
faithfulness(supported: Sequence[bool]) -> float
unsupported_indices(supported: Sequence[bool]) -> list[int]
```

### Рішення, які варто знати

- **Насичення.** Знаменник — унікальні коди бази, він не зсувається. Підпис «6+2» означає: 6 інтерв'ю до серії, серія з 2 інтерв'ю дала ≤ 5% нових кодів. Поруч завжди застереження авторів.
- **Van Westendorp.** «Занадто дешево» і «дешево» — спадні криві (частка з відповіддю ≥ p), «дорого» і «занадто дорого» — зростаючі (≤ p). Перетини: PMC = занадто дешево × дорого, PME = занадто дорого × дешево, OPP = занадто дешево × занадто дорого, IPP = дорого × дешево. Лінійна інтерполяція між точками сітки цін, на відрізку збігу — середина.
- **Opportunity.** Оцінки важливості й задоволеності парні (від тих самих респондентів), бутстреп по респондентах. Порогів «велика можливість» немає — лише ранжування з CI.

## Нові методики і зміни: формули та пороги

### Рівні доказовості (`calculators/evidence.py`)

Вага має кількість різних людей, а не згадок. Відповіді з `weak=True` показуються, але не рахуються.

1. Гіпотеза: менше 3 респондентів, крихкий сигнал або лише дані команди, бази знань, інтернету.
2. Сигнал: ≥ 3 респонденти і не крихкий.
3. Підтверджено: ≥ 2 різні методи, у кожному ≥ 2 людини. Методи: розмова (інтерв'ю і розшифровка разом), форма, анкета. Незвірені розшифровки тут не рахуються.
4. Перевірено поведінкою: є докази типу `behavior`.

Частка протидоказів `проти / (за ∪ проти)` рахується по незалежних людях. Від 0,25 рівень знижується на один, від 0,5 висновок спірний і стає гіпотезою. Це правило діє після всіх інших, зокрема для поведінкового рівня. Пороги 3, 2, 0,25 і 0,5 є проєктними рішеннями.

### Стійкість (`calculators/fragility.py`)

Проєктні правила на основі тріангуляції (Carter та ін., 2014).

- `signal_fragility`: крихкий, якщо один респондент дав понад 50% доказів. `survives_each_removal` (без будь-кого лишається ≥ 3) повертається окремо і на `fragile` не впливає.
- `top_k_stability`: які сигнали випадають із топ-k без кожного респондента.
- `top_k_frequency`: у якій частці з 1000 бутстреп-вибірок людей сигнал лишається в топ-k. Саме це використовує `prioritization` з порогом 0,8 (проєктне рішення, у реєстрі його немає).

### Інтервал Вілсона (`calculators/proportion.py`)

`p = k/n`, `centre = (p + z²/2n) / (1 + z²/n)`, `half = z·√(p(1−p)/n + z²/4n²) / (1 + z²/n)`, інтервал `centre ± half` у межах [0, 1], z = 1,96. Джерела: Wilson, 1927; Brown, Cai, DasGupta, 2001. Інтервал не виправляє зміщення невипадкової вибірки.

### Поріг випадкового сигналу (`calculators/noise.py`)

`s_min` є найменшим s, для якого `P(Bin(N, fp) ≥ s) ≤ α`, fp = 0,05, α = 0,05. Припущення про 5% хибних кодів і незалежність помилок. `prioritization` бере `max(3, s_min)` (проєктне рішення).

`paired_p_value` — точний тест Макнемара: `p = min(1, 2·P(Bin(n, 0.5) ≥ max(only_a, only_b)))`, `n = only_a + only_b`. Ним порівнюються сусідні за кількістю людей сигнали, межа 0,05.

### Довіра за мотивами CERQual (`calculators/confidence.py`)

Компоненти: методичні обмеження, узгодженість, достатність, релевантність. Починаємо з «висока» і знімаємо один щабель за кожен компонент із серйозним застереженням (висока, помірна, низька, дуже низька). Числового балу немає. Правило «мінус щабель» є проєктним рішенням. Самі застереження формує `prioritization`.

### Кано (`calculators/kano.py`)

- Категорія за таблицею Berger та ін., 1993. `CS+ = (A+O)/(A+O+M+I)`, `CS− = −(O+M)/(A+O+M+I)`, інтервали бутстрепом (2000, seed 42, 95%).
- Переважна категорія шукається серед усіх шести. Нічию розв'язує порядок M, O, A, I, R, Q.
- `significant` (тест Fong, рівень 90%): `|a − b| ≥ 1,65·√((a+b)(2n−a−b)/2n)`, де a і b дві найчастіші категорії.
- `needs_review`: частка Q+R ≥ 0,20 (проєктне рішення) або переважає R чи Q.

## Події

Немає: модуль не публікує і не слухає подій.

## Залежності

Ні від кого з модулів проєкту, чистий домен. Зовнішня бібліотека `numpy` (бутстреп, криві цін). Від `methods` залежать `survey_plan`, `coding`, `analysis`, `quant`, `prioritization`, `search`. HTTP-роутер віддає реєстр на `GET /api/methods` без авторизації.

## Приклад використання

```python
from app.modules.methods.api import Evidence, evidence_level, get_method, guest_saturation, item_cvi

item_cvi([4, 3, 2, 4]).kappa_star            # 0.667, I-CVI 0.75 < 0.78 → не пройшло

guest_saturation([10, 8, 6, 6, 2, 1, 1, 0]).summary
# 'Поріг ≤ 5% досягнуто на 6+2 інтерв'ю.'

level = evidence_level([
    Evidence("interview", "r1"),
    Evidence("interview", "r2"),
    Evidence("transcript", "r3", verified=False),
])
level.label                                   # 'сигнал': інтерв'ю і розшифровка це один метод
level.reasons

get_method("gut_feeling")                     # KeyError: передати питання людині
```

## Тести

```
cd backend
..\.venv\Scripts\python.exe -m pytest app/modules/methods -q
```

Перевіряються відомі значення: таблиця Кано з ТЗ, κ = 0,4 на прикладі з підручника, α = 0,743 на прикладі Krippendorff (2011), CVI при 3 з 4 експертів (Polit та ін., 2007), точка насичення «6+2», перетини Van Westendorp на штучних даних, інтервал Вілсона, поріг шуму, рівні доказовості й крихкість.
