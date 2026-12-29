"""Хто з опитаних наші: кілька кіл, чесність відбору, дві сторони поруч без зведення."""
import csv
import io

import pytest

from app.modules.ingestion.api import import_file
from app.modules.prioritization.api import add_clash, add_vision, choose, circles_of, clashes, drop_vision, ours, set_wish, sides
from app.modules.prioritization.application.ours import our_facts
from app.modules.prioritization.application.sides import side_facts
from app.modules.prioritization.infrastructure.models import SignalRow
from app.modules.projects.api import create_project
from app.modules.survey_plan.api import question_index, save_plan
from app.shared.db import SessionLocal
from tests.test_path import team  # noqa: F401

PLAN = {"goals": [], "hypotheses": [], "questions": [
    {"id": "Q1", "text": "Як ви зазвичай одягаєтеся?", "type": "multi", "options": ["багато чорного", "за модою", "базово"], "method": "style"},
    {"id": "Q2", "text": "Якого кольору остання річ?", "type": "single", "options": ["темна", "світла"]},
    {"id": "Q3", "text": "Чи купите?", "type": "single", "options": ["так", "ні"], "method": "intent"},
    {"id": "Q4", "text": "Де купуєте?", "type": "single", "options": ["онлайн", "у магазині"]},
    {"id": "Q6", "text": "Чи знали про нас?", "type": "single", "options": ["ні, вперше чую", "так, знаю вас"], "method": "knows_brand"},
    {"id": "Q8", "text": "Чи ходите на концерти?", "type": "single", "options": ["так", "ні"]},
]}
GOTH = {"name": "Готичні", "signs": [{"q": "Q1", "options": ["багато чорного"], "must": True}]}
CITY = {"name": "Модні міські", "signs": [{"q": "Q1", "options": ["за модою"], "must": True}]}


def _forms(ids):
    """Третина в чорному, третина за модою, третина базово; кожна шоста людина в чорному ще й стежить за модою."""
    out = io.StringIO()
    w = csv.DictWriter(out, ["respondent_id", "age_group", "seconds", "Q1", "Q2", "Q3", "Q4", "Q6", "Q8"])
    w.writeheader()
    for i in ids:
        kind = i % 3
        style = ("багато чорного; за модою" if i % 18 == 0 else "багато чорного") if kind == 0 else "за модою" if kind == 1 else "базово"
        w.writerow({"respondent_id": f"C{i:02d}", "age_group": "25–34", "seconds": 200, "Q1": style, "Q2": "темна" if kind == 0 else "світла", "Q3": "так" if i % 2 else "ні",
                    "Q4": "онлайн" if i % 4 < 2 else "у магазині", "Q6": "ні, вперше чую", "Q8": "" if i == 5 else "так" if i % 5 else "ні"})
    return out.getvalue().encode()


@pytest.fixture()
def crowd():
    with SessionLocal() as s:
        pid = create_project(s, "Кола", category="сукні").id
        save_plan(s, pid, PLAN)
        import_file(s, pid, "forms.csv", _forms(range(60)), question_index(PLAN))
        yield s, pid


def _signal(s, pid, title, level, yes, no=()):
    q = lambda who: [{"respondent": c, "quote": f"слова {c}"} for c in who]  # noqa: E731
    s.add(SignalRow(project_id=pid, key=title, theme_key=title, title=title, claim=f"Люди хочуть: {title}", level=level, level_label="", n_respondents=len(yes),
                    evidence=q(yes), counter_evidence=q(no), extra={"people": list(yes)}))
    s.commit()


def test_two_circles_live_side_by_side(crowd):
    s, pid = crowd
    choose(s, pid, [GOTH, CITY], "Обидві нам близькі", "А")
    d = ours(s, pid)
    goth, city = d["circles"]
    assert (goth["people"], city["people"]) == (20, 24) and d["several"] == 4 and d["people"] == 40 and d["outside"] == 20
    assert "Q2" in {f["q"] for f in goth["found"]} and not any(f["q"] == "Q1" for f in goth["found"] + goth["weak"])
    pair = d["pairs"][0]
    assert (pair["both"], pair["only_a"], pair["only_b"]) == (4, 16, 20) and "Q2" in {f["q"] for f in pair["found"]}
    assert set(circles_of(s, pid)["of"]["C00"]) == {"Готичні", "Модні міські"}


def test_people_who_like_the_idea_cannot_be_the_sign(crowd):
    s, pid = crowd
    for q, option in (("Q3", "так"), ("Q6", "так, знаю вас")):
        with pytest.raises(ValueError, match="відбирати не можна"):
            choose(s, pid, [{"name": "Прихильні", "signs": [{"q": q, "options": [option]}]}], "", "А")
    assert not {"Q3", "Q6"} & {c["q"] for c in ours(s, pid)["choices"]}


def test_circle_that_wants_no_more_than_others_is_shown_so(crowd):
    s, pid = crowd
    choose(s, pid, [GOTH], "", "А")
    idea = ours(s, pid)["circles"][0]["idea"]
    assert idea["state"] == "same" and idea["ours"]["n"] == 20 and idea["rest"]["n"] == 40 and idea["ways"]
    assert our_facts(s, pid)["circle_cold"] == "Готичні"


def test_circle_drawn_after_answers_waits_for_new_people(crowd):
    s, pid = crowd
    choose(s, pid, [GOTH], "", "А")
    d = ours(s, pid)
    assert not d["chosen_before"] and d["changes"] == 1 and d["circles"][0]["new"] == {"people": 0, "needed": 10, "enough": False}
    choose(s, pid, [GOTH], "лише пояснення", "А")
    assert ours(s, pid)["changes"] == 1  # пояснення не є новою спробою
    import_file(s, pid, "more.csv", _forms(range(60, 95)), question_index(PLAN))
    d = ours(s, pid)
    assert d["circles"][0]["new"]["enough"] and our_facts(s, pid)["circles_unproven"] == 0


def test_circle_drawn_before_answers_is_a_plan():
    with SessionLocal() as s:
        pid = create_project(s, "Наперед").id
        save_plan(s, pid, PLAN)
        choose(s, pid, [GOTH], "", "А")
        import_file(s, pid, "forms.csv", _forms(range(30)), question_index(PLAN))
        d = ours(s, pid)
        assert d["chosen_before"] and d["changes"] == 0 and our_facts(s, pid)["circles_unproven"] == 0


def test_silence_is_not_a_no(crowd):
    s, pid = crowd
    choose(s, pid, [{"name": "Концертні", "signs": [{"q": "Q8", "options": ["так"], "must": True}]}], "", "А")
    d = ours(s, pid)
    assert d["unknown"] == 1 and "C05" not in circles_of(s, pid)["outside"]


def test_circles_need_names_and_signs(crowd):
    s, pid = crowd
    for bad in ([{**GOTH, "name": " "}], [GOTH, GOTH], [{"name": "Х", "signs": [{"q": "Q1", "options": ["немає такого"]}]}],
                [{**GOTH, "name": str(i)} for i in range(5)]):
        with pytest.raises(ValueError):
            choose(s, pid, bad, "", "А")


def test_two_circles_can_pull_one_thing_apart(crowd):
    s, pid = crowd
    choose(s, pid, [GOTH, CITY], "", "А")
    _signal(s, pid, "темне", 3, ["C03", "C06", "C09"], ["C01", "C04", "C07"])
    _signal(s, pid, "кишені", 2, ["C01", "C03"])
    found = clashes(s, pid)
    assert [(c["kind"], c["wants"], c["minds"]) for c in found] == [("circles", "Готичні", "Модні міські")]


def test_same_people_want_one_and_refuse_the_other(crowd):
    s, pid = crowd
    _signal(s, pid, "тепле", 2, ["C01", "C02", "C03"])
    _signal(s, pid, "тонке", 2, ["C04", "C05"], ["C01", "C02"])
    assert [(c["kind"], c["people"]) for c in clashes(s, pid)] == [("same_people", 2)]


def test_sides_stay_apart_and_closed_until_own_answer(client, team):  # noqa: F811
    pid, first, second = team["id"], team["first"], team["second"]
    url = f"/api/projects/{pid}/sides"
    with SessionLocal() as s:
        _signal(s, pid, "кишені", 3, ["C01", "C02", "C03"])
        add_vision(s, pid, "ручна вишивка", "А")
        points = [i["point"] for i in sides(s, pid)["items"]]
        assert points == ["Люди хочуть: кишені", "ручна вишивка"]
    for p, w in zip(points, (0, 3)):
        assert client.put(url + "/wishes", headers=first, json={"point": p, "wish": w}).status_code == 200
    seen = client.get(url, headers=second).json()
    assert not seen["opened"] and all(i["wishes"] == {} and i["wanted"] is None and i["side"] is None for i in seen["items"])
    with SessionLocal() as s:
        assert side_facts(s, pid)["vision_silent"] is None  # поки оцінили не всі, вказівка теж мовчить
    for p, w in zip(points, (3, 3)):
        client.put(url + "/wishes", headers=second, json={"point": p, "wish": w})
    seen = client.get(url, headers=second).json()
    assert seen["opened"] and [i["side"] for i in seen["items"]][1] == "founders"
    assert seen["items"][0]["apart"] and not {"verdict", "score", "call"} & set(seen["items"][0])
    with SessionLocal() as s:
        f = side_facts(s, pid)
        assert (f["vision_silent_name"], f["wishes_apart_name"]) == ("ручна вишивка", "кишені")
        add_clash(s, pid, points[0], points[1], "вишивка не витримає кишені", "А")
        assert clashes(s, pid)[-1]["kind"] == "team"
        drop_vision(s, pid, next(i["id"] for i in sides(s, pid)["items"] if i["own"]))
        assert not clashes(s, pid) and len(sides(s, pid)["items"]) == 1


def test_wish_is_only_for_known_points(crowd):
    s, pid = crowd
    _signal(s, pid, "кишені", 3, ["C01"])
    with pytest.raises(KeyError):
        set_wish(s, pid, 1, "вигадане", 3)
    with pytest.raises(ValueError):
        set_wish(s, pid, 1, "Люди хочуть: кишені", 7)


def test_not_knowing_yet_is_an_answer(crowd):
    s, pid = crowd
    assert ours(s, pid)["state"] == "none"
    choose(s, pid, [], "Ще придивляємось", "А")
    d = ours(s, pid)
    assert d["state"] == "unknown" and not d["ready"] and d["changes"] == 0
    dark = next(c for c in d["clues"] if c["option"] == "багато чорного")
    assert dark["firm"] and dark["with"][0]["option"] == "темна"
    assert not {"Q3", "Q6"} & {c["q"] for c in d["clues"]}
    assert our_facts(s, pid)["audience_state"] == "unknown"


def test_guess_may_be_only_words(crowd):
    s, pid = crowd
    choose(s, pid, [{"name": "Ті, хто не любить метушні", "signs": []}, GOTH], "", "А")
    d = ours(s, pid)
    assert d["state"] == "guess" and d["in_words"] == ["Ті, хто не любить метушні"] and [c["name"] for c in d["circles"]] == ["Готичні"]
    assert circles_of(s, pid)["names"] == ["Готичні"]


def test_who_is_not_heard_yet():
    with SessionLocal() as s:
        pid = create_project(s, "Не чули").id
        save_plan(s, pid, PLAN)
        assert ours(s, pid)["unheard"] == []
        import_file(s, pid, "forms.csv", _forms([i for i in range(40) if i % 3]), question_index(PLAN))
        assert ours(s, pid)["unheard"][0]["options"] == ["багато чорного"]
