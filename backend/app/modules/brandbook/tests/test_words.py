from app.modules.brandbook.domain.naming import classes_in, words_in
from app.modules.brandbook.domain.promises import forbidden_in, unproven


def test_loud_words_need_a_proof_nearby():
    assert unproven(["Екологічна тканина для щодня."]) == ["екологічна"]
    assert unproven(["Екологічна тканина: сертифікат GOTS."]) == []
    assert unproven(["Ніколи не пишемо «екологічний» без доказу."]) == []
    assert unproven(["Спокійна річ на щодня."]) == []


def test_forbidden_words_are_found_in_any_ending():
    assert forbidden_in("Беремо найкраще. Це розкішна річ для тебе.", ["розкішний"]) == [("Це розкішна річ для тебе.", "розкішний")]
    assert forbidden_in("Проста річ.", ["розкішний"]) == []


def test_lists():
    assert classes_in("25 і 35, а 99 не буває") == {25, 35}
    assert words_in("Спокій, дощ;\nремесло") == ["спокій", "дощ", "ремесло"]
