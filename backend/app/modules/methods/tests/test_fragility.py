from app.modules.methods.api import signal_fragility, top_k_stability


def test_dominant_respondent_is_fragile():
    r = signal_fragility(["r1", "r1", "r1", "r1", "r2", "r3"])
    assert r.top_respondent == "r1"
    assert r.top_share == 4 / 6
    assert r.fragile
    assert r.n_respondents == 3
    assert not r.survives_each_removal  # без будь-кого лишиться 2 < 3


def test_robust_signal():
    r = signal_fragility(["r1", "r2", "r3", "r4", "r1"])
    assert not r.fragile and r.survives_each_removal and r.reasons == []


def test_exactly_half_is_not_fragile():
    assert not signal_fragility(["r1", "r1", "r2", "r3"]).fragile


def test_top_k_stability_detects_change():
    signals = {
        "S1": ["a", "b", "c", "d"],
        "S2": ["a", "b", "c"],
        "S3": ["a", "b", "c"],
        "S4": ["b", "c", "d"],
        "S5": ["x", "y"],  # тримається в топ-5 лише завдяки x
        "S6": ["c", "d"],
    }
    r = top_k_stability(signals, k=5)
    assert r.baseline == ["S1", "S2", "S3", "S4", "S5"]  # нічия S5/S6 — за назвою
    assert not r.stable
    assert r.changed_by["x"] == ["S5"]
    assert {"S5", "S6"} <= r.fragile_signals


def test_top_k_stable_when_margins_large():
    signals = {"S1": ["a", "b", "c", "d"], "S2": ["a", "b", "c", "e"], "S3": ["f"]}
    r = top_k_stability(signals, k=2)
    assert r.baseline == ["S1", "S2"] and r.stable and not r.fragile_signals
