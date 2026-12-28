"""Наскрізний прогін конвеєра на демонстраційному наборі в офлайн-режимі (без звернень до API)."""
import time

import pytest

from app.modules.coding.infrastructure.models import CodeAssignmentRow
from app.shared.db import SessionLocal


def _wait(client, url, headers, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        st = client.get(url, headers=headers).json()
        if st["status"] != "running":
            return st
        time.sleep(0.3)
    raise AssertionError("конвеєр не зупинився вчасно")


@pytest.fixture(scope="module")
def demo(client, project, analyst):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/demo", headers=analyst)
    assert r.status_code == 200
    return r.json()


def test_demo_import(demo):
    assert demo["respondents"] >= 41
    assert demo["replacements"] >= 15  # знеособлення спрацювало


def test_no_personal_data_after_import(client, project, analyst, demo):
    frags = client.get(f"/api/projects/{project['id']}/fragments", headers=analyst).json()
    text = " ".join(f["text"] for f in frags)
    for leaked in ("Оксана", "Мельничук", "Ковальчук", "418 25 93", "oksana.dovhonoga", "yaryna.plyushka"):
        assert leaked not in text


def test_pipeline_stops_at_each_gate_and_needs_reason(client, project, analyst, demo):
    pid = project["id"]
    url = f"/api/projects/{pid}/pipeline"
    client.post(url + "/run", headers=analyst)
    st = _wait(client, url, analyst)
    assert st["status"] == "waiting" and st["waiting_gate"]["key"] == "data"

    # без причини рішення не приймається
    r = client.post(f"/api/projects/{pid}/decisions", headers=analyst, json={"gate": "data", "choice": "approve", "reason": ""})
    assert r.status_code == 422

    for gate, choice in [("data", "approve"), ("codebook", "approve"), ("signals", "approve"), ("alternative", "all")]:
        st = client.get(url, headers=analyst).json()
        assert st["waiting_gate"]["key"] == gate
        r = client.post(f"/api/projects/{pid}/decisions", headers=analyst,
                        json={"gate": gate, "choice": choice, "reason": "автотест конвеєра"})
        assert r.status_code == 200
        client.post(url + "/run", headers=analyst)
        st = _wait(client, url, analyst)
    assert st["status"] == "done", st
    assert len(client.get(f"/api/projects/{pid}/decisions", headers=analyst).json()) == 4


def test_audit_finds_planted_defects(client, project, analyst):
    findings = client.get(f"/api/projects/{project['id']}/plan/audit", headers=analyst).json()["findings"]
    codes = {(f["question_id"], f["problem_code"]) for f in findings}
    assert ("Q9", "ASSUMPTION_LEADING") in codes
    assert ("Q11", "CLARITY_DOUBLE") in codes
    assert ("Q13", "HYPOTHETICAL") in codes
    assert ("Q24", "CLARITY_TERM") in codes
    assert any(f["goal_id"] == "G6" and f["kind"] == "coverage" for f in findings)


def test_all_evidence_quotes_are_verbatim(client, project, analyst):
    sig = client.get(f"/api/projects/{project['id']}/signals", headers=analyst).json()["signals"]
    frags = {f["code"]: f["text"].lower() for f in client.get(f"/api/projects/{project['id']}/fragments", headers=analyst).json()}
    assert sig
    for s in sig:
        for e in s["evidence"]:
            if e["fragment"] in frags:
                assert e["quote"].lower().strip() in frags[e["fragment"]]


def test_every_thesis_shows_where_it_came_from(client, project, analyst):
    """Немає сигналу без цитати «за», а «проти» — це цитати або чесна позначка, що шукали й не знайшли."""
    base = f"/api/projects/{project['id']}"
    for x in client.get(base + "/signals", headers=analyst).json()["signals"]:
        assert x["evidence"], x["key"]
        assert x["counter_evidence"] or x["counter_check"]["searched"], x["key"]
        assert x["confidence"]["label"] and x["reasons"]
    for t in client.get(base + "/themes", headers=analyst).json()["themes"]:
        assert t["evidence"] and "counter_evidence" in t
    for h in client.get(base + "/signals", headers=analyst).json()["hypotheses"]:
        assert h["for"] or h["status"] != "supported"


def test_fabricated_quote_is_rejected(project):
    """Перевірка цитат: цитата, якої немає у фрагменті, не потрапляє в докази."""
    from app.modules.coding.application import commands as coding
    from app.modules.coding.application.commands import CodingOut
    from app.modules.ingestion.api import fragments

    with SessionLocal() as s:
        f = fragments(s, project["id"], limit=1)[0]
        fake = CodingOut.model_validate({"fragments": [{"fragment_id": f["code"], "assignments": [
            {"code_id": "PAIN_SLIDING", "quote": "цього речення респондентка ніколи не казала", "stance": "for"}]}]})
        original = coding._code_batch
        coding._code_batch = lambda *a, **k: fake
        try:
            coding.code_all(s, project["id"], workers=1)
        finally:
            coding._code_batch = original
        rows = s.query(CodeAssignmentRow).filter_by(project_id=project["id"]).all()
        assert rows and all(not r.verbatim for r in rows)


def test_evidence_levels_never_confirmed_by_unverified_transcripts_only(client, project, analyst):
    for s in client.get(f"/api/projects/{project['id']}/signals", headers=analyst).json()["signals"]:
        if s["level"] >= 3:
            assert set(s["source_types"]) - {"transcript"}, s["key"]


def test_report_and_budget(client, project, analyst):
    r = client.get(f"/api/projects/{project['id']}/report.md", headers=analyst)
    assert r.status_code == 200 and "## Сигнали" in r.text and "рекомендуємо" not in r.text.lower()
    b = client.get("/api/llm/budget", headers=analyst).json()
    assert b["mode"] == "fake" and b["limit_usd"] == 50


def test_reset_requires_new_decisions(client, project, analyst):
    """Після перезапуску з етапу старі рішення в журналі не відкривають ворота автоматично."""
    pid = project["id"]
    url = f"/api/projects/{pid}/pipeline"
    assert client.post(url + "/reset", headers=analyst, json={"stage": "alternatives"}).status_code == 200
    client.post(url + "/run", headers=analyst)
    st = _wait(client, url, analyst)
    assert st["status"] == "waiting" and st["waiting_gate"]["key"] == "alternative"
    r = client.post(f"/api/projects/{pid}/decisions", headers=analyst,
                    json={"gate": "alternative", "choice": "B", "reason": "перевірка перезапуску"})
    assert r.status_code == 200
    client.post(url + "/run", headers=analyst)
    assert _wait(client, url, analyst)["status"] == "done"
