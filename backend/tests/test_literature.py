"""Звірка з дослідженнями: вигадане й відкликане не показуємо, рівня не змінюємо, довіру знижуємо на крок."""
import pytest

from app.modules.prioritization.api import resettle, signal_rows
from app.modules.prioritization.infrastructure.models import SignalRow
from app.modules.projects.api import create_project
from app.modules.research.api import check, literature
from app.modules.research.infrastructure.catalogs import CatalogDown, OfflineCatalog
from app.shared.db import SessionLocal
from app.shared.events import collect

CLAIM = "Люди готові платити більше за міцну сумку"


class Tricky(OfflineCatalog):
    """До справжніх праць домішано вигадану, відкликану і ту, назва якої не збігається з каталогом."""

    def search(self, query, since, limit):
        base = {"year": 2025, "venue": "", "abstract": "Everybody pays more. Always.", "review": False, "cited": 0, "funders": []}
        return [{**base, "doi": "10.9999/none", "title": "Invented paper about bags", "retracted": False},
                {**base, "doi": "10.9999/pulled", "title": "Pulled paper about bags", "retracted": True},
                {**base, "doi": self.WORKS[0]["doi"], "title": "Quite another title of a paper", "retracted": False}, *super().search(query, None, limit)]


class Down(OfflineCatalog):
    def search(self, query, since, limit):
        raise CatalogDown("немає мережі")


@pytest.fixture()
def study():
    with SessionLocal() as s:
        pid = create_project(s, "Лялька", category="сумки").id
        s.add(SignalRow(project_id=pid, key="S1", theme_key="T1", title="Ціна", claim=CLAIM, level=2, level_label="сигнал", reasons=[], n_respondents=8,
                        claim_kind="future", source_types=["form", "interview"], extra={"words_level": 2, "people": [], "agreed": 5}))
        s.commit()
        resettle(s, pid)
        yield s, pid


def test_order_matters():
    with SessionLocal() as s:
        pid = create_project(s, "Без висновків").id
        with pytest.raises(ValueError, match="Спершу"):
            check(s, pid)


def test_only_real_papers_and_one_step_down(study):
    s, pid = study
    before = signal_rows(s, pid)[0]
    level, label = before.level, before.extra["confidence"]["label"]
    r = check(s, pid, cat=Tricky())
    titles = [x["title"] for x in r["checked"][0]["sources"]]
    assert titles and not any("Invented" in t or "Pulled" in t or "Quite" in t for t in titles)
    assert r["checked"][0]["contradicts"] == len(titles) and "вони дивилися на покупки, а ми питали словами" in r["checked"][0]["reasons"]
    s.expire_all()
    x = signal_rows(s, pid)[0]
    labels = ("дуже низька", "низька", "помірна", "висока")
    assert x.level == level and labels.index(label) - labels.index(x.extra["confidence"]["label"]) == 1
    facts = {k: v for part in collect(s, "JourneyFacts", {"project_id": pid, "known": {}}) for k, v in part.items()}
    assert facts["literature_contradicts"] == 1 and facts["literature_only"] == 0


def test_no_network_is_not_silence(study):
    s, pid = study
    r = check(s, pid, cat=Down())
    assert r["checked"][0]["status"] == "not_checked" and "не перевірено" in r["checked"][0]["status_label"]
    assert literature(s, pid)["checked"][0]["sources"] == []


def test_route(client, project, viewer, analyst):
    url = f"/api/projects/{project['id']}/research/literature"
    assert client.get(url, headers=viewer).status_code == 200 and client.post(url, headers=viewer, json={}).status_code == 403
