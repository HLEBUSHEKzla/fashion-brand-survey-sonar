"""Стеля рівня: слова не стають покупками, скільки б людей їх не сказали."""
from app.modules.prioritization.domain.claims import ceiling, final_level, guess_kind


def test_kind_is_read_from_the_claim():
    assert guess_kind("Люди готові платити 1200 грн за таку річ") == "future"
    assert guess_kind("Колготки обирають через щільність тканини") == "cause"
    assert guess_kind("Колготки сповзають протягом дня") == "experience"


def test_words_have_a_ceiling():
    assert ceiling("future", [], False)["level"] == 2
    assert ceiling("cause", [], False)["level"] == 2
    assert ceiling("experience", [], False)["level"] == 3 and ceiling("experience", [], False)["only_words"]


def test_only_own_people_never_confirm():
    cap = ceiling("experience", [], True)
    assert cap["level"] == 2 and "знають вас" in cap["reason"]
    # показали шафу, але це знову свої
    assert ceiling("experience", [{"rung": 3, "audience": "own"}], True)["level"] == 2
    assert ceiling("future", [{"rung": 6, "audience": "strangers"}], True)["level"] == 4


def test_deed_lifts_to_the_ceiling_and_failure_drops():
    passed = lambda rung: [{"rung": rung, "audience": "", "outcome": "passed"}]  # noqa: E731
    assert final_level(2, passed(5), ceiling("future", passed(5), False)["level"]) == 3
    assert final_level(2, passed(6), ceiling("future", passed(6), False)["level"]) == 4
    assert final_level(1, passed(6), 4) == 1  # тест є, а людей, які про це сказали, замало
    assert final_level(3, [{"outcome": "failed"}], 4) == 1
    assert final_level(3, [{"outcome": "few"}], 2) == 2
