"""Публічний фасад модуля methods. Інші модулі імпортують лише звідси."""

from app.modules.methods.domain.calculators import criteria
from app.modules.methods.domain.calculators.contrast import benjamini_hochberg, fisher_exact
from app.modules.methods.domain.calculators.agreement import (
    cohen_kappa,
    krippendorff_alpha_nominal,
    landis_koch_band,
    needs_recode,
)
from app.modules.methods.domain.calculators.bootstrap import bootstrap_ci
from app.modules.methods.domain.calculators.confidence import LABELS, Concern, confidence
from app.modules.methods.domain.calculators.cvi import (
    ItemCVI,
    PlanCVI,
    chance_agreement,
    i_cvi,
    item_cvi,
    modified_kappa,
    plan_cvi,
    s_cvi_ave,
)
from app.modules.methods.domain.calculators.evidence import (
    Evidence,
    EvidenceAssessment,
    EvidenceLevel,
    count_by_source,
    evidence_level,
)
from app.modules.methods.domain.calculators.fragility import (
    FragilityResult,
    TopKStability,
    signal_fragility,
    top_k_frequency,
    top_k_stability,
)
from app.modules.methods.domain.calculators.kano import (
    EVALUATION_TABLE,
    KanoResult,
    analyze_attribute,
    category_counts,
    classify_respondents,
    dominant_category,
    kano_category,
    satisfaction_coefficients,
)
from app.modules.methods.domain.calculators.laddering import (
    Ladder,
    Link,
    implication_matrix,
    value_map,
    value_maps,
)
from app.modules.methods.domain.calculators.maxdiff import (
    MaxDiffScore,
    MaxDiffTask,
    maxdiff_counts,
)
from app.modules.methods.domain.calculators.opportunity import (
    OpportunityResult,
    opportunity,
    opportunity_from_ratings,
    rank_opportunities,
    top_box_score,
)
from app.modules.methods.domain.calculators.noise import min_supporters, paired_p_value
from app.modules.methods.domain.calculators.proportion import wilson_interval
from app.modules.methods.domain.calculators.ragas import faithfulness, unsupported_indices
from app.modules.methods.domain.calculators.saturation import (
    SaturationResult,
    SaturationStep,
    guest_saturation,
    new_codes_per_interview,
)
from app.modules.methods.domain.calculators.semantic_differential import (
    mean_profile,
    osgood_d,
    rank_by_distance,
)
from app.modules.methods.domain.calculators.van_westendorp import (
    PriceCurves,
    VanWestendorpResult,
    cumulative_curves,
    van_westendorp,
)
from app.modules.methods.domain.calculators.verbatim import is_verbatim, normalize_text
from app.modules.methods.domain.calculators.decisions import (
    assumption_priority,
    brier,
    check_price_limit,
    equal_weights,
    rank_gap,
    rank_gap_scores,
    rank_gap_words,
    two_group_size,
)
from app.modules.methods.domain.calculators.answers import (
    CAUSE,
    EXPERIENCE,
    FUTURE,
    KIND_LABELS,
    RUNGS,
    attention_signs,
    intent_margin,
    level_ceiling,
    own_correction,
    question_versions,
    removal_margin,
    repeat_agreement,
)
from app.modules.methods.domain.calculators.audience import CORE, NEAR, OTHER, UNKNOWN, membership, people_to_reach, side_of
from app.modules.methods.domain.calculators.naming import (
    latin,
    association_match,
    name_similarity,
    value_coverage,
)
from app.modules.methods.domain.calculators.money import (
    break_even,
    cash_flow,
    corrected_price,
    discount_effect,
    markup,
    sensitivity,
    simulate,
    unit_cost,
    unit_net,
)
from app.modules.methods.domain.calculators.collection import (
    abc_classes,
    batch_quantity,
    best_sets,
    demand_test_size,
    doubts_coverage,
    random_combination,
    reference_sameness,
    size_shares,
    test_outcome,
    theme_depth,
    true_demand,
    weeks_left,
)
from app.modules.methods.domain.calculators.collection import bigger_order
from app.modules.methods.domain.calculators.money import chance_at_least, season_result
from app.modules.methods.domain.entities import Method, SourceRef
from app.modules.methods.domain.registry import REGISTRY_VERSION, get_method, list_methods, param, threshold
from app.modules.methods.domain.registry_goods import FULL_PRICE

__all__ = [
    "FULL_PRICE",
    "bigger_order",
    "chance_at_least",
    "season_result",
    "criteria",
    "latin",
    "CORE",
    "NEAR",
    "OTHER",
    "UNKNOWN",
    "membership",
    "people_to_reach",
    "side_of",
    "fisher_exact",
    "benjamini_hochberg",
    # реєстр
    "Method",
    "SourceRef",
    "REGISTRY_VERSION",
    "get_method",
    "list_methods",
    # А1
    "ItemCVI",
    "PlanCVI",
    "i_cvi",
    "chance_agreement",
    "modified_kappa",
    "item_cvi",
    "s_cvi_ave",
    "plan_cvi",
    # А2–А3
    "normalize_text",
    "is_verbatim",
    # А4
    "cohen_kappa",
    "krippendorff_alpha_nominal",
    "landis_koch_band",
    "needs_recode",
    # А5
    "SaturationStep",
    "SaturationResult",
    "guest_saturation",
    "new_codes_per_interview",
    # А7
    "Ladder",
    "Link",
    "implication_matrix",
    "value_map",
    "value_maps",
    # А8
    "EVALUATION_TABLE",
    "KanoResult",
    "kano_category",
    "classify_respondents",
    "category_counts",
    "satisfaction_coefficients",
    "dominant_category",
    "analyze_attribute",
    # А9
    "OpportunityResult",
    "top_box_score",
    "opportunity",
    "opportunity_from_ratings",
    "rank_opportunities",
    "bootstrap_ci",
    # А10
    "MaxDiffTask",
    "MaxDiffScore",
    "maxdiff_counts",
    # А11
    "PriceCurves",
    "VanWestendorpResult",
    "cumulative_curves",
    "van_westendorp",
    # А12
    "mean_profile",
    "osgood_d",
    "rank_by_distance",
    # А14
    "FragilityResult",
    "TopKStability",
    "signal_fragility",
    "top_k_stability",
    "top_k_frequency",
    "Evidence",
    "EvidenceAssessment",
    "EvidenceLevel",
    "evidence_level",
    "count_by_source",
    "wilson_interval",
    "min_supporters",
    "paired_p_value",
    "Concern",
    "confidence",
    "LABELS",
    # А17
    "faithfulness",
    "unsupported_indices",
    # шлях створення бренду
    "param",
    "threshold",
    "assumption_priority",
    "brier",
    "check_price_limit",
    "equal_weights",
    "rank_gap",
    "rank_gap_scores",
    "rank_gap_words",
    "two_group_size",
    "CAUSE",
    "EXPERIENCE",
    "FUTURE",
    "KIND_LABELS",
    "RUNGS",
    "attention_signs",
    "intent_margin",
    "level_ceiling",
    "own_correction",
    "question_versions",
    "removal_margin",
    "repeat_agreement",
    "association_match",
    "name_similarity",
    "value_coverage",
    "break_even",
    "cash_flow",
    "corrected_price",
    "discount_effect",
    "markup",
    "sensitivity",
    "simulate",
    "unit_cost",
    "unit_net",
    "abc_classes",
    "batch_quantity",
    "best_sets",
    "demand_test_size",
    "doubts_coverage",
    "random_combination",
    "reference_sameness",
    "size_shares",
    "test_outcome",
    "theme_depth",
    "true_demand",
    "weeks_left",
]
