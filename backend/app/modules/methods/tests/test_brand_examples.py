"""Контрольні приклади з додатка В ТЗ шляху і крайні випадки."""
import pytest

from app.modules.methods import api as m


def test_assumption_queue():
    assert (m.assumption_priority(3, 1), m.assumption_priority(2, 3)) == (9, 2)
    with pytest.raises(ValueError):
        m.assumption_priority(4, 1)


def test_rank_gap():
    r = m.rank_gap(list("12345"), list("31254"))
    assert (r["sum"], r["max"], r["gap"]) == (6, 12, 0.5)
    assert m.rank_gap(list("123"), list("123"))["gap"] == 0
    assert m.rank_gap(list("1234"), list("4321"))["gap"] == 1
    with pytest.raises(ValueError):
        m.rank_gap(["a"], ["b"])


def test_group_size_and_forecasts():
    assert m.two_group_size(0.30, 0.65) == 31
    assert m.brier([(0.8, True), (0.6, False)]) == pytest.approx(0.20)
    assert m.brier([]) is None
    assert m.check_price_limit(0.6, 60_000, 50_000) == pytest.approx(20_000)


def test_words():
    r = m.intent_margin(120, 200, 0.05)
    assert r["low"] == pytest.approx(0.531, abs=5e-4) and r["needed_ratio"] == pytest.approx(0.094, abs=5e-4) and r["holds"]
    assert not m.intent_margin(120, 200, 0.6)["holds"]
    assert m.intent_margin(0, 50, 0.05)["needed_ratio"] is None
    c = m.own_correction(6, 40)
    assert (round(c["share"], 2), round(c["low"], 2), round(c["high"], 2)) == (0.15, 0.07, 0.29)
    assert m.own_correction(6, 19) is None


def test_ceiling_by_claim_kind():
    assert [m.level_ceiling(k) for k in (m.EXPERIENCE, m.CAUSE, m.FUTURE)] == [3, 2, 2]
    assert [m.level_ceiling(m.FUTURE, r) for r in range(1, 8)] == [2, 2, 3, 3, 3, 4, 4]
    assert m.level_ceiling(m.CAUSE, 3) == 2 and m.level_ceiling(m.CAUSE, 4) == 3
    assert m.level_ceiling(m.EXPERIENCE, 3) == 4


def test_removal_margin():
    people = [f"p{i}" for i in range(6)]
    assert m.removal_margin(people, lambda left: len(left) >= 3) == 4
    assert m.removal_margin(people, lambda left: len(left) >= 6) == 1


def test_attention_needs_two_signs():
    assert m.attention_signs(20, 90, [3, 3, 3, 3, 3], False)["suspicious"]
    assert not m.attention_signs(20, 90, [3, 4, 3, 2, 3], False)["suspicious"]
    assert not m.attention_signs(None, None, [], True)["suspicious"]


def test_repeat_and_versions():
    r = m.repeat_agreement(["так"] * 6 + ["ні"] * 6, ["так"] * 5 + ["ні"] * 7)
    assert r["observed"] == pytest.approx(11 / 12) and r["chance"] == pytest.approx(0.5) and r["kappa"] == pytest.approx(0.833, abs=1e-3)
    assert m.repeat_agreement(["так"] * 3, ["так"] * 3) is None
    assert m.repeat_agreement(["так"] * 12, ["так"] * 12)["kappa"] is None
    assert m.question_versions(28, 30, 12, 30)["differs"]
    assert not m.question_versions(15, 30, 14, 30)["differs"]
    assert m.question_versions(3, 5, 4, 30) is None


def test_names():
    assert m.name_similarity("тавіра", "тавера")["spelling"] == pytest.approx(5 / 6)
    assert m.name_similarity("тавіра", "тавера")["check"]
    assert not m.name_similarity("мальва", "корсо")["check"]
    assert m.name_similarity("Vitra", "вітра")["latin"] == 1
    a = m.association_match(["спокій"], [["спокій"]] * 6 + [["сон"]] * 9)
    assert (round(a["share"], 2), round(a["low"], 2), round(a["high"], 2)) == (0.40, 0.20, 0.64)
    assert m.association_match([], [["сон"]]) is None


def test_equal_weights_shaky():
    r = m.equal_weights({"А": {"x": 5, "y": 1, "z": 3}, "Б": {"x": 2, "y": 4, "z": 2}})
    assert r["winner"] == "А" and r["shaky"]
    assert not m.equal_weights({"А": {"x": 5, "y": 5}, "Б": {"x": 1, "y": 1}})["shaky"]


def test_value_coverage():
    r = m.value_coverage({"турбота": {"річ": "запасна пара"}, "чесність": {}}, ["річ", "пакування"])
    assert r["share"] == 0.5 and r["empty_values"] == ["чесність"] and r["empty_touchpoints"] == ["пакування"]


def test_money():
    net = m.unit_net(1200, commission=0.10, acquiring=0.02, tax=0.05, ads=0.06)
    assert net == pytest.approx(924)
    assert m.break_even(60_000, net - 400, 1200) == {"units": 115, "revenue": 138_000}
    assert m.break_even(60_000, 0, 1200) is None
    k = m.markup(1200, 400)
    assert k["markup"] == 3 and k["price_for_target"] == pytest.approx(1320) and k["cost_for_target"] == pytest.approx(363.64, abs=0.01) and k["below"]
    assert not m.markup(1320, 400)["below"]
    assert m.unit_cost(200, 100, 20, 0.1, 0.05) == pytest.approx(320 * 1.1 / 0.95)
    assert m.corrected_price(1200) == pytest.approx(991.74, abs=0.01)
    d = m.discount_effect(1200, 400, 0.23, 0.2)
    assert d["margin_discounted"] == pytest.approx(339.2) and d["times"] == pytest.approx(1.54, abs=5e-3)
    assert m.discount_effect(1200, 900, 0.23, 0.2)["times"] is None


def test_sensitivity():
    rows = {r["key"]: r for r in m.sensitivity({"price": 1200, "cost": 400}, lambda v: v["price"] * 0.77 - v["cost"])}
    assert rows["price"]["up"] == pytest.approx(616.4) and rows["cost"]["up"] == pytest.approx(484)
    assert list(rows) == ["price", "cost"]


def test_cash_flow():
    r = m.cash_flow([-120, -20, 30, 45, 50, 40])
    assert r["deepest"] == -140 and r["deepest_month"] == 2 and r["payback_month"] == 6
    assert m.cash_flow([])["balance"] == []
    assert m.cash_flow([10, 10])["payback_month"] is None and m.cash_flow([10, 10])["deepest"] == 0


def test_simulation_is_repeatable():
    run = lambda: m.simulate({"q": (0, 50, 100)}, lambda v: v["q"] - 50)  # noqa: E731
    a = run()
    assert a == run() and a["runs"] == 5000 and a["out_of_money"] == pytest.approx(0.5, abs=0.03) and a["p10"] < a["p50"] < a["p90"]
    assert m.simulate({"q": (5, 5, 5)}, lambda v: v["q"])["out_of_money"] == 0


def test_item_sets():
    items = {"А": (40, {"n1": 9, "n2": 3, "n3": 0}), "Б": (35, {"n1": 0, "n2": 9, "n3": 0}),
             "В": (30, {"n1": 1, "n2": 0, "n3": 9}), "Г": (50, {"n1": 9, "n2": 9, "n3": 0})}
    best = m.best_sets({"n1": 3, "n2": 2, "n3": 1}, items, 80)
    assert (best[0]["items"], best[0]["score"]) == (["В", "Г"], 54)
    assert best[1]["score"] == 45 and best[2]["score"] <= 45
    assert ["А", "Б"] in [b["items"] for b in best]
    assert m.best_sets({"n1": 3}, items, 5) == []


def test_sizes_quantity_and_demand():
    s = m.size_shares({"M": 12, "S": 28}, {"S": 25, "M": 25, "L": 25, "XL": 25})
    assert s["M"] == pytest.approx(0.283, abs=5e-4) and sum(s.values()) == pytest.approx(1)
    q = m.batch_quantity(524, 150, 200, 60)
    assert q["ratio"] == pytest.approx(0.777, abs=5e-4) and q["units"] == 246
    assert m.batch_quantity(524, 0, 200, 60) is None
    assert m.demand_test_size(0.02, 0.04) == 391
    assert m.true_demand(40, 5, 8) == 64 and m.true_demand(40, 0, 8) is None


def test_demand_outcome():
    assert m.test_outcome(2, 60, 0.02, 0.04)["outcome"] == "few"
    assert m.test_outcome(30, 400, 0.02, 0.04)["outcome"] == "passed"
    assert m.test_outcome(4, 400, 0.02, 0.04)["outcome"] == "failed"
    assert m.test_outcome(120, 4000, 0.02, 0.04)["outcome"] == "between"
    assert m.test_outcome(50, 60, None)["outcome"] == "few"
    with pytest.raises(ValueError):
        m.test_outcome(5, 3, 0.02)


def test_abc_and_collection_helpers():
    assert m.abc_classes({"a": 5}) is None
    abc = m.abc_classes({f"i{n}": v for n, v in enumerate([400, 300, 100, 60, 50, 30, 20, 20, 10, 10])})
    assert abc["i0"] == abc["i1"] == "A" and abc["i9"] == "C"
    assert not m.theme_depth([("море", "сукня"), ("хвиля", "сукня")])["enough"]
    assert m.theme_depth([("море", "сукня"), ("сіль", "светр"), ("човен", "сумка")])["enough"]
    assert m.reference_sameness(["X", "x", "X", "Y"])["same"] and not m.reference_sameness(["X", "Y"])["same"]
    assert m.random_combination({"річ": ["сукня"], "тема": []}, 1) == {"річ": "сукня"}
    c = m.doubts_coverage({"розмір": 9, "доставка": 3}, ["доставка"])
    assert c["share"] == 0.5 and c["top"] == "розмір"
    assert m.weeks_left(20, 10, 2) == 4 and m.weeks_left(20, 0, 2) is None


def test_every_method_says_when_how_and_where_it_ends():
    from app.modules.methods.domain.registry import list_methods

    for x in list_methods():
        assert x.source_url.startswith("https://") and x.purpose, x.method_id
        assert x.conditions and x.example and x.notes, f"{x.method_id}: потрібні умова, приклад і межа"


def test_examples_in_the_guide_are_true():
    assert m.item_cvi([4, 4, 3, 2]).i_cvi == 0.75
    assert m.krippendorff_alpha_nominal([[1, 1, 1], [0, 0, 0], [1, 1, 0], [0, 0, 0], [1, 1, 1]]) == pytest.approx(0.75)
    assert m.opportunity(9, 4) == 14 and m.osgood_d([1, 2, 3], [1, 4, 5]) == pytest.approx(2.83, abs=0.01)
    assert m.fisher_exact(9, 12, 4, 14) == pytest.approx(0.047, abs=0.001)
    assert m.wilson_interval(12, 40) == pytest.approx((0.18, 0.45), abs=0.006)
    assert m.repeat_agreement([1] * 6 + [0] * 4, [1] * 5 + [0] * 5)["kappa"] == pytest.approx(0.8)
    assert m.question_versions(16, 20, 8, 20)["p"] == pytest.approx(0.022, abs=0.001)
    assert m.equal_weights({"А": {"a": 5, "b": 4, "c": 2}, "Б": {"a": 3, "b": 3, "c": 5}})["shaky"]
    assert m.attention_signs(40, 200, [3] * 5, False)["suspicious"]


def test_belonging_to_a_circle():
    assert m.membership([True, False], [True, False]) == (m.NEAR, 0.5)
    assert m.membership([True, True], [True, False])[0] == m.CORE
    assert m.membership([False, True], [True, False])[0] == m.OTHER
    assert m.membership([None, True], [True, False])[0] == m.UNKNOWN
    assert m.people_to_reach(50, 6, 40) == {"from": 172, "likely": 334, "to": 709}
    assert m.people_to_reach(50, 0, 40)["to"] is None
    assert [m.side_of(*x) for x in ((True, True), (False, True), (True, False), (False, False))] == ["both", "people", "founders", "nobody"]
