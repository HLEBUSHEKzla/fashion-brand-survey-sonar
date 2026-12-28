import pytest

from app.modules.methods.api import (
    Ladder,
    faithfulness,
    implication_matrix,
    is_verbatim,
    normalize_text,
    unsupported_indices,
    value_maps,
)


def test_verbatim_normalizes_spaces_and_quotes():
    text = "Я  купую «тільки»\nнатуральне, бо це важливо"
    assert is_verbatim('купую "тільки" натуральне', text)
    assert not is_verbatim("купую тільки штучне", text)
    assert not is_verbatim("   ", text)
    assert normalize_text("п’ять") == "п'ять"


def test_faithfulness():
    assert faithfulness([True, True, False, True]) == 0.75
    assert unsupported_indices([True, False, False]) == [1, 2]
    with pytest.raises(ValueError):
        faithfulness([])


def _ladders():
    natural = ("натуральна тканина", "A")
    comfort = ("комфорт", "C")
    care = ("турбота про себе", "V")
    return [
        Ladder("r1", [natural, comfort, care]),
        Ladder("r1", [natural, comfort, care]),  # повтор того самого респондента
        Ladder("r2", [natural, comfort, care]),
        Ladder("r3", [natural, care]),
    ]


def test_implication_matrix_one_contribution_per_respondent():
    m = implication_matrix(_ladders())
    link = m[("натуральна тканина", "комфорт")]
    assert link.n_direct == 2  # r1 рахується один раз
    nc = m[("натуральна тканина", "турбота про себе")]
    assert nc.n_direct == 1 and nc.n_indirect == 2 and nc.n_total == 3


def test_value_maps_at_several_cutoffs():
    maps = value_maps(_ladders(), cutoffs=[1, 2, 3])
    assert len(maps[1]) == 3
    assert {(l.source, l.target) for l in maps[2]} == {
        ("натуральна тканина", "комфорт"),
        ("комфорт", "турбота про себе"),
    }
    assert maps[3] == []


def test_ladder_level_validation():
    with pytest.raises(ValueError):
        Ladder("r1", [("x", "Z")])
