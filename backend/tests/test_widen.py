"""Думка, яку різні люди сказали різними словами поза кодбуком, має стати кодом, а поодинока ні."""
from types import SimpleNamespace

from app.modules.coding.application import widen as w
from app.modules.coding.application.queries import assignments, codebook, new_code_notes
from app.modules.coding.infrastructure.models import CodebookRow, CodingNoteRow
from app.modules.ingestion.infrastructure.models import FragmentRow, RespondentRow
from app.shared.db import SessionLocal

PID = 9101
TEXTS = ["Її ім'я мене тільки притягує.", "Куплю, бо це вона.", "Через неї і зацікавилась.", "Хочу кишеньку на поясі."]


def test_repeated_thought_becomes_code(client, monkeypatch):
    def run(**kw):
        if kw["schema"] is w.MergeOut:
            return SimpleNamespace(parsed=w.MergeOut(codes=[
                w.FoundCode(name="Засновниця приваблює", definition="d", include="i", exclude="e", note_ids=[0, 1, 2]),
                w.FoundCode(name="Кишенька", definition="d", include="i", exclude="e", note_ids=[3, 3, 99])]))
        hits = [w.Hit(fragment_id=f"W{i}-1", code_id="NEW_1", quote=TEXTS[i]) for i in range(3) if f"W{i}-1" in kw["user"]]
        if "W3-1" in kw["user"]:
            hits.append(w.Hit(fragment_id="W3-1", code_id="NEW_1", quote="цього ніхто не казав"))
        return SimpleNamespace(parsed=w.CollectOut(hits=hits))

    monkeypatch.setattr(w, "get_gateway", lambda: SimpleNamespace(run=run))
    with SessionLocal() as s:
        s.add(CodebookRow(project_id=PID, version=1, status="approved", codes=[]))
        for i, t in enumerate(TEXTS):
            r = RespondentRow(project_id=PID, code=f"W{i}", source_type="interview")
            s.add(r)
            s.flush()
            s.add(FragmentRow(project_id=PID, respondent_id=r.id, code=f"W{i}-1", source_type="interview", text=t))
            s.add(CodingNoteRow(project_id=PID, fragment_code=f"W{i}-1", kind="new_code", note=f"думка {i}: опис"))
        s.commit()
        assert w.widen_codebook(s, PID) == {"new_codes": 1, "assignments": 3}
        cb = codebook(s, PID)
        assert cb["version"] == 2 and [c["name"] for c in cb["codes"]] == ["Засновниця приваблює"]
        assert cb["codes"][0]["respondents"] == 3 and cb["codes"][0]["example_source"].startswith("W")
        assert all(a.verbatim for a in assignments(s, PID))
        assert [f for f, _ in new_code_notes(s, PID)] == ["W3-1"]
