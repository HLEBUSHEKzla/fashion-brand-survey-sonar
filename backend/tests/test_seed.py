"""Тестовий набір про трикотаж: завантаження, вади в даних, видалення без впливу на інші проєкти."""
import json

import pytest

from app import seed
from app.modules.competitors.api import listing as competitors
from app.modules.identity.api import Role, role_in
from app.modules.ideas.api import listing as ideas
from app.modules.ingestion.api import data_quality, fragments, respondents
from app.modules.knowledge.api import documents
from app.modules.orchestration.api import state
from app.modules.projects.infrastructure.models import ProjectRow
from app.modules.survey_plan.api import cvi, get_plan, question_index
from app.shared.config import get_settings
from app.shared.db import SessionLocal
from tests.conftest import PASSWORD


@pytest.fixture
def loaded(client, tmp_path, monkeypatch):
    users = [{"email": f"seed-{r}@test.local", "name": r, "role": r, "password": PASSWORD} for r in ("owner", "viewer")]
    path = tmp_path / "users.json"
    path.write_text(json.dumps({"project": "Проєкт для сідера", "users": users}), encoding="utf-8")
    monkeypatch.setattr(get_settings(), "seed_file", str(path))
    with SessionLocal() as s:
        people = seed.team(s)
        pid = seed.load_data(s, people)
        yield s, pid, people
        seed.reset(s)


def test_fills_every_manual_screen(loaded):
    s, pid, people = loaded
    by_source = {}
    for r in respondents(s, pid):
        by_source[r["source_type"]] = by_source.get(r["source_type"], 0) + 1
    assert by_source == {"form": 31, "interview": 6, "transcript": 3}
    assert len(competitors(s, pid)) == 4 and len(ideas(s, pid)) == 4 and len(documents(s, pid)) == 2
    assert cvi(s, pid)
    assert {role_in(s, uid, pid) for uid, _, _ in people} == {Role.OWNER, Role.VIEWER}
    assert all(st["status"] == "pending" for st in state(s, pid)["stages"])  # аналіз не запускається


def test_personal_data_and_planted_defects(loaded):
    s, pid, _ = loaded
    text = " ".join(f["text"] for f in fragments(s, pid, limit=10000))
    # «Злата» словник вважає прикметником: таке ім'я прибирає людина на екрані «Дані» (див. seed/knitwear/README.md)
    for leaked in ("Мирослава", "Соломія", "@solomiya", "Черненко", "000 02 06", "000 03 02"):
        assert leaked not in text
    codes = {r["code"] for r in respondents(s, pid)}
    assert "F29" not in codes  # анкета неповнолітньої
    quality = data_quality(s, pid, question_index(get_plan(s, pid)))
    flags = {r["code"]: {f["kind"] for f in r["flags"]} for r in quality["respondents"]}
    assert "duplicate" in flags["F30"] and "attention" in flags["F31"] and "inconsistent" in flags["F32"]


def test_repeat_is_refused_and_reset_is_local(loaded):
    s, pid, people = loaded
    others = s.query(ProjectRow).count() - 1
    with pytest.raises(seed.SeedError):
        seed.load_data(s, people)
    assert seed.reset(s) and not seed.reset(s)
    assert s.query(ProjectRow).count() == others
