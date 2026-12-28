import pytest

from app.modules.methods.api import MaxDiffTask, maxdiff_counts


def test_counts_scores_and_ranking():
    tasks = [
        MaxDiffTask(["ціна", "якість", "дизайн"], best="якість", worst="ціна"),
        MaxDiffTask(["якість", "дизайн", "доставка"], best="якість", worst="доставка"),
        MaxDiffTask(["ціна", "дизайн", "доставка"], best="дизайн", worst="ціна"),
    ]
    scores = {s.item: s for s in maxdiff_counts(tasks)}
    assert scores["якість"].score == pytest.approx(1.0)
    assert scores["ціна"].score == pytest.approx(-1.0)
    assert scores["дизайн"].score == pytest.approx(1 / 3)
    assert scores["доставка"].score_100 == pytest.approx(-50.0)
    assert scores["якість"].rank == 1 and scores["ціна"].rank == 4


def test_invalid_task():
    with pytest.raises(ValueError):
        MaxDiffTask(["a", "b"], best="c", worst="a")
    with pytest.raises(ValueError):
        MaxDiffTask(["a", "b"], best="a", worst="a")
