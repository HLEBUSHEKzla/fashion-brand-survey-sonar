"""Реєстр методик (ТЗ: «Лише методики з реєстру», «Алгоритми і формули з першоджерел»).

Кожна аналітична операція — виклик методики звідси. Невідомий id означає,
що методики немає, і агент має передати питання людині, а не імпровізувати.

Пороги з позначкою «проєктне рішення» не є вимогою джерела. `verified=False`
означає «звірити» за повним текстом першоджерела перед релізом.
"""

from __future__ import annotations

import copy
from dataclasses import replace

from app.modules.methods.domain.entities import Method
from app.modules.methods.domain.guide import GUIDE
from app.modules.methods.domain.registry_brand import BRAND_METHODS
from app.modules.methods.domain.registry_goods import GOODS_METHODS

REGISTRY_VERSION = "2026-12-29"

_METHODS: tuple[Method, ...] = (
    Method(
        method_id="cvi",
        name="Змістова валідність плану (I-CVI, S-CVI/Ave, модифікована каппа)",
        purpose="Етап 0: наскільки питання плану релевантні цілям дослідження (А1).",
        source_title="Polit, Beck, Owen, 2007; Polit і Beck, 2006",
        source_url="https://pubmed.ncbi.nlm.nih.gov/17654487/",
        params={"scale": [1, 2, 3, 4], "relevant_ratings": [3, 4], "min_experts": 3},
        thresholds={"i_cvi_min": 0.78, "s_cvi_ave_min": 0.90},
        verified=False,
        notes=(
            "I-CVI ≥ 0,78 при ≥3 експертах — Polit, Beck, Owen (2007). "
            "S-CVI/Ave 0,90 — суворіший орієнтир, проєктне рішення, звірити. "
            "Експерти — лише люди, оцінки моделі в індекс не входять."
        ),
    ),
    Method(
        method_id="qas99",
        name="QAS-99: перевірка питань анкети",
        purpose="Етап 0: дефекти кожного питання за вісьмома кроками QAS-99 (А2).",
        source_title="Willis, Lessler. Question Appraisal System QAS-99",
        source_url=(
            "https://cybercemetery.unt.edu/archive/oilspill/20121017060645/"
            "http:/appliedresearch.cancer.gov/areas/cognitive/qas99.pdf"
        ),
        params={
            "steps": [
                "прочитання",
                "інструкції",
                "ясність",
                "припущення",
                "знання й пам'ять",
                "чутливість і упередження",
                "варіанти відповіді",
                "інше",
            ],
            "require_verbatim_fragment": True,
        },
        notes="Загальної оцінки питання немає: лише список дефектів з дослівним фрагментом.",
    ),
    Method(
        method_id="coding_verbatim",
        name="Кодування фрагментів з перевіркою дослівних цитат",
        purpose="Фази 1–2 тематичного аналізу: код + дослівна цитата + впевненість (А3).",
        source_title="Braun і Clarke, 2006; LLM-in-the-loop (Dai та ін., 2023)",
        source_url="https://arxiv.org/pdf/2310.15100",
        params={
            "quote_must_be_substring": True,
            "normalize": ["пробіли", "лапки", "апострофи"],
            "low_confidence_reruns": 2,
            "majority_vote": False,
        },
        notes="Якщо три прогони не збіглися, фрагмент іде людині.",
    ),
    Method(
        method_id="intercoder_kappa",
        name="Каппа Коена (модель — людина)",
        purpose="Надійність кодування на золотому наборі, окремо для кожного коду (А4).",
        source_title="O'Connor і Joffe, 2020; шкала Landis і Koch, 1977",
        source_url="https://doi.org/10.1177/1609406919899220",
        params={"gold_set_share": [0.10, 0.25], "per_code_binary": True},
        thresholds={"recode_below": 0.61},
        notes="Поріг 0,61 (межа «суттєвої згоди») — проєктне рішення.",
    ),
    Method(
        method_id="krippendorff_alpha",
        name="Альфа Кріппендорфа (номінальна)",
        purpose="Надійність при трьох і більше кодувальниках (А4).",
        source_title="Hayes і Krippendorff, 2007",
        source_url=(
            "https://www.asc.upenn.edu/sites/default/files/2021-03/"
            "Answering%20the%20Call%20for%20a%20Standard%20Reliability%20Measure"
            "%20for%20Coding%20Data.pdf"
        ),
        params={"level": "nominal", "min_coders": 3},
        thresholds={"recode_below": 0.61},
        notes="Поріг 0,61 — проєктне рішення, як для каппи.",
    ),
    Method(
        method_id="saturation_guest2020",
        name="Насичення за Guest, Namey, Chen (2020)",
        purpose="Чи досить уже інтерв'ю: частка нових кодів у серії відносно бази (А5).",
        source_title="Guest, Namey, Chen, 2020. A simple method to assess and report thematic saturation",
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC7200005",
        params={"base": 4, "run": 2, "conservative_run": 3},
        thresholds={"new_info_max": 0.05, "strict_new_info_max": 0.0},
        notes=(
            "Метод розрахований на коди, що виникають під час аналізу. У Сонарі кодбук складено наперед, "
            "тому система показує криву, усереднену за перестановками порядку, і не оголошує насичення."
        ),
    ),
    Method(
        method_id="themes_reflexive_ta",
        name="Тематичний аналіз з кодбуком + незалежна тематична модель",
        purpose="Фази 3–5: теми з кодів, перевірка кластеризацією, суперечливі випадки (А6).",
        source_title="Braun і Clarke, 2006; Grootendorst, 2022 (BERTopic)",
        source_url="https://en.wikipedia.org/wiki/Thematic_analysis",
        params={
            "phases": 6,
            "human_approved_phases": [4, 5],
            "support_unit": "respondent",
            "mvp_topic_model": "NMF на TF-IDF після лематизації",
        },
        notes=(
            "Це codebook TA, а не рефлексивний варіант: там каппу й насичення не рахують (Braun, Clarke, 2021). "
            "Збіг з NMF порівнюється з 95-м перцентилем випадкових наборів того самого розміру."
        ),
    ),
    Method(
        method_id="laddering",
        name="Laddering і ієрархічна карта цінностей",
        purpose="Матриця імплікацій A→C→V і карта зв'язків вище порога (А7).",
        source_title="Reynolds і Gutman, 1988. Laddering Theory, Method, Analysis, and Interpretation",
        source_url="https://is.muni.cz/el/1456/jaro2013/MPH_MVPS/39278324/LadderingTheoy_original.pdf",
        params={"levels": ["A", "C", "V"], "one_contribution_per_respondent": True},
        thresholds={"candidate_cutoffs": [1, 2, 3, 4, 5]},
        notes=(
            "Один внесок респондента в зв'язок і набір порогів — проєктні рішення. "
            "Універсального cutoff немає: людина обирає поріг і пише його в журнал."
        ),
    ),
    Method(
        method_id="kano",
        name="Модель Кано",
        purpose="Категорії атрибутів A/O/M/I/R/Q і коефіцієнти CS+/CS− (А8).",
        source_title="Berger та ін., 1993. Kano's methods for understanding customer-defined quality",
        source_url="https://www.walden-family.com/public/cqm-journal/2-4-Whole-Issue.pdf",
        params={"n_boot": 2000, "seed": 42, "ci": 0.95},
        thresholds={"review_share_qr": 0.20},
        notes="Межа частки Q+R для перегляду атрибута (0,20) — проєктне рішення.",
    ),
    Method(
        method_id="opportunity_odi",
        name="Opportunity score (Outcome-Driven Innovation)",
        purpose="Наскільки потреба важлива й погано закрита (А9).",
        source_title="Strategyn; Ulwick, What Customers Want, 2005",
        source_url="https://strategyn.com/quantify-your-customers-unmet-needs",
        params={
            "scale": [1, 2, 3, 4, 5],
            "top_box": [4, 5],
            "scale_out": 10,
            "variant": "capped",
            "n_boot": 2000,
            "seed": 42,
            "ci": 0.95,
        },
        verified=False,
        notes=(
            "За замовчуванням Opp = Imp + max(Imp − Sat, 0); відповідність Ulwick 2005 звірити. "
            "Варіант Strategyn без обмеження теж доступний. Фіксованих меж «велика можливість» немає."
        ),
    ),
    Method(
        method_id="maxdiff_counts",
        name="MaxDiff: бал за підрахунком",
        purpose="Швидкий бал пункту: частка «найважливіше» мінус частка «найменш важливе» (А10).",
        source_title="Louviere, Flynn, Marley. Best-Worst Scaling; Sawtooth MaxDiff scores",
        source_url="https://sawtoothsoftware.com/help/discover/analysis/maxdiff/maxdiff-scores",
        params={"score_range": [-100, 100]},
        notes="Індивідуальні корисності (HB-MNL) — поза MVP.",
    ),
    Method(
        method_id="hypothesis_criteria",
        name="Критерій гіпотези, записаний до даних",
        purpose="Модель перекладає критерій у формулу, не бачачи відповідей; частку, інтервал і вердикт рахує код.",
        source_title="Nosek та ін., 2018, The preregistration revolution; Wilson, 1927",
        source_url="https://doi.org/10.1073/pnas.1708274114",
        params={"min_group": 5, "logic": "тризначна логіка Кліні: невідоме не стає вердиктом"},
        notes="Групи до 5 відповідей не порівнюються — проєктне рішення. Поріг усередині інтервалу Вілсона позначається як хиткий.",
    ),
    Method(
        method_id="group_contrast",
        name="Порівняння груп: точний тест Фішера з поправкою Бенджаміні — Гохберга",
        purpose="Хто саме відповідає інакше: кожен варіант порівнюється між групою і рештою анкет.",
        source_title="Fisher, 1922; Benjamini & Hochberg, 1995",
        source_url="https://doi.org/10.1111/j.2517-6161.1995.tb02031.x",
        params={"min_group": 5, "fdr": 0.1},
        notes="Розріз пошуковий: різниця, знайдена в тих самих даних, є гіпотезою для другої хвилі, а не доказом.",
    ),
    Method(
        method_id="van_westendorp",
        name="Van Westendorp Price Sensitivity Meter",
        purpose="Межі прийнятної ціни з чотирьох кумулятивних кривих (А11).",
        source_title="Van Westendorp's Price Sensitivity Meter",
        source_url="https://en.wikipedia.org/wiki/Van_Westendorp%27s_Price_Sensitivity_Meter",
        params={
            "inverted_curves": ["too_cheap", "cheap"],
            "intersections": {
                "PMC": ["too_cheap", "expensive"],
                "PME": ["too_expensive", "cheap"],
                "OPP": ["too_cheap", "too_expensive"],
                "IPP": ["expensive", "cheap"],
            },
            "interpolation": "linear",
        },
        notes="Розширення NMS (крива виручки) — після MVP, коефіцієнти калібрування додасть власник.",
    ),
    Method(
        method_id="semantic_differential",
        name="Семантичний диференціал: D Осгуда",
        purpose="Відстань профілю мудборду до цільового профілю ДНК бренду (А12).",
        source_title="Osgood, Suci, Tannenbaum, 1957. The Measurement of Meaning",
        source_url="https://en.wikipedia.org/wiki/Semantic_differential",
        params={"same_pairs_and_scale_required": True},
    ),
    Method(
        method_id="hybrid_rrf",
        name="Reciprocal Rank Fusion",
        purpose="Злиття повнотекстового й векторного пошуку за рангами (А13), після MVP.",
        source_title="Cormack, Clarke, Büttcher, 2009",
        source_url="https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf",
        params={"k": 60, "rerank_top": 50, "corpus_tokens_threshold": 200_000},
    ),
    Method(
        method_id="loo_fragility",
        name="Стійкість сигналу: аналіз «без одного»",
        purpose="Чи тримається сигнал і топ пріоритетів без кожного респондента (А14).",
        source_title="Carter та ін., 2014 (тріангуляція); проєктні правила Сонара",
        source_url="https://pubmed.ncbi.nlm.nih.gov/25158659/",
        params={"top_k": 5, "min_respondents": 3},
        thresholds={"max_single_respondent_share": 0.5},
        notes="Проєктні правила: >50% доказів від одного респондента — «крихкий». Рівень знижується, лише якщо без цієї людини "
              "лишається менше трьох прихильників або змінюється топ-5.",
    ),
    Method(
        method_id="evidence_levels",
        name="Рівні доказовості",
        purpose="Гіпотеза / сигнал / підтверджено / перевірено поведінкою (А14, «Рівні доказовості»).",
        source_title="Carter та ін., 2014; Lincoln і Guba, 1985; проєктні правила Сонара",
        source_url="https://pubmed.ncbi.nlm.nih.gov/25158659/",
        params={"signal_min_respondents": 3, "triangulation_min_source_types": 2, "triangulation_min_per_type": 2},
        thresholds={"counter_evidence_share": 0.25, "disputed_share": 0.5},
        notes=(
            "Рівень виставляє код, а не модель. Цитата з незвіреної розшифровки "
            "не може бути єдиною опорою «підтверджено». Частка «проти» рахується від усіх, хто висловився; межі 0,25 і 0,5 — проєктні рішення."
        ),
    ),
    Method(
        method_id="noise_threshold",
        name="Поріг випадкового сигналу",
        purpose="Скільки людей треба, щоб тема не пояснювалася помилками кодувальника.",
        source_title="Біноміальний розподіл; проєктне правило Сонара",
        source_url="https://en.wikipedia.org/wiki/Binomial_distribution",
        params={"false_positive_rate": 0.05, "alpha": 0.05},
        notes="Частка помилок 5% — припущення до появи золотого набору. Теми, перевірені людиною, порога не потребують.",
    ),
    Method(
        method_id="cerqual_confidence",
        name="Довіра до висновку за мотивами GRADE-CERQual",
        purpose="Словесна оцінка довіри з причинами: метод, узгодженість, достатність, релевантність.",
        source_title="Lewin та ін., 2018. Applying GRADE-CERQual to qualitative evidence synthesis findings",
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC5791047/",
        params={"levels": ["висока", "помірна", "низька", "дуже низька"]},
        notes="Метод створено для огляду багатьох досліджень; пристосування до одного дослідження — проєктне рішення.",
    ),
    Method(
        method_id="wilson_interval",
        name="Інтервал Вілсона для частки",
        purpose="Наскільки точна частка за малої вибірки. Зміщення невипадкової вибірки не виправляє.",
        source_title="Wilson, 1927; Brown, Cai, DasGupta, 2001",
        source_url="https://doi.org/10.1214/ss/1009213286",
        params={"ci": 0.95},
    ),
    Method(
        method_id="code_self_check",
        name="Самоперевірка спірних кодів за кодбуком",
        purpose="Код, з яким не погодився другий кодувальник, перевіряється ще раз за визначенням.",
        source_title="Самоперевірка міток LLM у якісному кодуванні, 2025",
        source_url="https://arxiv.org/abs/2511.09785",
        notes="В експерименті авторів каппа зросла з 0,32 до 0,64 на розмітці уроків. На даних Сонара не міряли.",
    ),
    Method(
        method_id="cove_skeptic",
        name="Скептик за Chain-of-Verification",
        purpose="Перевірочні питання до висновку, кожне розв'язується окремо від чернетки (А15).",
        source_title="Dhuliawala та ін., 2023 (CoVe); Zheng та ін., 2023 (LLM-as-a-judge)",
        source_url="https://arxiv.org/abs/2309.11495",
        params={
            "verdicts": ["тримається", "слабшає", "не тримається"],
            "swap_positions": True,
            "different_model": True,
        },
    ),
    Method(
        method_id="reference_class",
        name="Зовнішній погляд і premortem",
        purpose="Оцінка ідей через клас подібних рішень і premortem (А16).",
        source_title="Kahneman і Lovallo, 1993; Klein, 2007",
        source_url="https://pubsonline.informs.org/doi/10.1287/mnsc.39.1.17",
        params={"use_distribution_not_best_case": True, "effect_as_range": True},
    ),
    Method(
        method_id="ragas_faithfulness",
        name="Faithfulness відповіді чату (RAGAS)",
        purpose="Частка тверджень відповіді, які підтверджує знайдений контекст (А17).",
        source_title="Es та ін., 2023. RAGAS",
        source_url="https://arxiv.org/abs/2309.15217",
    ),
    Method(
        method_id="jtbd",
        name="Jobs-to-be-Done / Outcome-Driven Innovation",
        purpose="Переписати скарги у формат бажаного результату; далі opportunity score.",
        source_title="Ulwick. Outcome-Driven Innovation",
        source_url="https://en.wikipedia.org/wiki/Outcome-Driven_Innovation",
        params={"statement_format": "напрям + метрика + об'єкт + уточнення контексту"},
    ),
)

_METHODS += BRAND_METHODS + GOODS_METHODS


def _explained(m: Method) -> Method:
    """Умова, приклад і межа стоять біля кожного методу: без них число не має права з'явитися."""
    when, example, limit = GUIDE[m.method_id]
    return replace(m, conditions=when, notes=m.notes or limit, params={**m.params, "example": m.params.get("example") or example})


_METHODS = tuple(_explained(m) for m in _METHODS)

_BY_ID: dict[str, Method] = {m.method_id: m for m in _METHODS}
if len(_BY_ID) != len(_METHODS):  # pragma: no cover - захист від дублювання id
    raise RuntimeError("У реєстрі методик дубльовані method_id")


def get_method(method_id: str) -> Method:
    """Методика за id. Невідомий id — KeyError: поза реєстром рахувати не можна."""
    try:
        return copy.deepcopy(_BY_ID[method_id])
    except KeyError:
        raise KeyError(
            f"Методики «{method_id}» немає в реєстрі. Передайте питання людині."
        ) from None


def list_methods() -> list[Method]:
    """Усі методики реєстру (копії, щоб ніхто не змінив пороги на льоту)."""
    return [copy.deepcopy(m) for m in _METHODS]


def threshold(method_id: str, name: str) -> float:
    """Поріг методики; калькулятори беруть значення за замовчуванням саме звідси."""
    return _BY_ID[method_id].thresholds[name]


def param(method_id: str, name: str):
    """Параметр методики за замовчуванням."""
    return _BY_ID[method_id].params[name]
