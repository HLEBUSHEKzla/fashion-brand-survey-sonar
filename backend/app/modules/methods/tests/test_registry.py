import pytest

from app.modules.methods.api import get_method, list_methods

EXPECTED_IDS = {
    "cvi",
    "qas99",
    "coding_verbatim",
    "intercoder_kappa",
    "krippendorff_alpha",
    "saturation_guest2020",
    "themes_reflexive_ta",
    "laddering",
    "kano",
    "opportunity_odi",
    "maxdiff_counts",
    "van_westendorp",
    "semantic_differential",
    "loo_fragility",
    "cove_skeptic",
    "reference_class",
    "ragas_faithfulness",
    "jtbd",
}


def test_registry_has_all_methods_with_sources():
    methods = {m.method_id: m for m in list_methods()}
    assert EXPECTED_IDS <= set(methods)
    for m in methods.values():
        assert m.source_title and m.source_url.startswith("http")


def test_unknown_method_raises():
    with pytest.raises(KeyError):
        get_method("gut_feeling")


def test_thresholds_from_tz():
    assert get_method("cvi").thresholds == {"i_cvi_min": 0.78, "s_cvi_ave_min": 0.90}
    assert get_method("cvi").verified is False  # S-CVI/Ave 0.90 — «звірити»
    assert get_method("intercoder_kappa").thresholds["recode_below"] == 0.61
    sat = get_method("saturation_guest2020")
    assert (sat.params["base"], sat.params["run"], sat.thresholds["new_info_max"]) == (4, 2, 0.05)
    assert get_method("loo_fragility").thresholds["max_single_respondent_share"] == 0.5
    assert get_method("opportunity_odi").verified is False


def test_registry_returns_copies():
    m = get_method("cvi")
    m.thresholds["i_cvi_min"] = 0.1
    assert get_method("cvi").thresholds["i_cvi_min"] == 0.78
