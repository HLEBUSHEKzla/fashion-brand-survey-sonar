"""Повторне опитування і різниця в тому, як засновники розставили важливе."""
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.modules.ingestion.infrastructure.models import RespondentRow
from app.modules.methods.api import rank_gap_scores
from app.modules.prioritization.api import then_and_now
from app.modules.prioritization.application.sides import _order
from app.shared.db import SessionLocal, utcnow
from tests.test_words import survey  # noqa: F401 — фікстура з анкетами


def _shift(s, pid, codes_from: int, days: int):
    rows = list(s.scalars(select(RespondentRow).where(RespondentRow.project_id == pid).order_by(RespondentRow.code)))
    for r in rows[codes_from:]:
        r.created_at = utcnow() + timedelta(days=days)
    s.commit()


def test_one_survey_has_nothing_to_compare_with(survey):  # noqa: F811
    s, pid = survey
    r = then_and_now(s, pid)
    assert r["now"] is None and r["last"] and not r["found"]


def test_longest_pause_splits_two_surveys(survey):  # noqa: F811
    s, pid = survey
    _shift(s, pid, 20, 200)
    r = then_and_now(s, pid)
    assert (r["then"]["people"], r["now"]["people"]) == (20, 19) and r["tested"] > 0
    assert r["then"]["until"] < r["now"]["since"]


def test_short_pause_splits_nothing(survey):  # noqa: F811
    s, pid = survey
    _shift(s, pid, 20, 10)
    assert then_and_now(s, pid)["now"] is None


def test_equal_marks_share_a_place():
    same = {"а": 3, "б": 2, "в": 0}
    assert rank_gap_scores(same, {"а": 2, "б": 1, "в": 0})["gap"] == 0  # порядок той самий, хоч оцінки інші
    assert rank_gap_scores(same, {"а": 0, "б": 2, "в": 3})["gap"] == 1
    assert rank_gap_scores({"а": 1, "б": 1, "в": 1}, same) == {"gap": 0.5, "sum": 2, "max": 4, "top": ["а", "в"]}
    with pytest.raises(ValueError):
        rank_gap_scores(same, {"а": 1})


def test_most_different_pair_is_shown():
    titles = {"а": "Тиша", "б": "Колір", "в": "Ціна"}
    wishes = {1: {"а": 3, "б": 2, "в": 0}, 2: {"а": 3, "б": 1, "в": 0}, 3: {"а": 0, "б": 2, "в": 3}}
    r = _order({1: "Перша людина", 2: "Друга людина", 3: "Третя людина"}, wishes, titles)
    assert "Третя людина" in (r["a"], r["b"]) and r["words"] == "порядок дуже різний" and set(r["about"]) == {"Тиша", "Ціна"}
    assert _order({1: "Перша людина"}, wishes, titles) is None
    assert _order({1: "Перша людина", 3: "Третя людина"}, wishes, {"а": "Тиша", "б": "Колір"}) is None  # двох пунктів замало
