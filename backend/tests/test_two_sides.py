"""Прихильники і противники однієї речі не можуть разом рахуватися як «за»."""
from app.modules.analysis.infrastructure.models import ThemeRow, side
from app.modules.coding.infrastructure.models import CodeAssignmentRow
from app.modules.ingestion.infrastructure.models import FragmentRow, RespondentRow
from app.modules.prioritization.api import build_signals, signal_rows
from app.shared.db import SessionLocal


def test_opposite_codes_are_counted_against(client, project):
    from app.modules.projects.api import create_project
    with SessionLocal() as s:
        pid = create_project(s, "Дві сторони").id
        s.add(ThemeRow(project_id=pid, key="T1", name="Дропи приваблюють", claim="Лімітовані випуски приваблюють покупчинь.",
                       code_ids=["LIKE"], opposing_code_ids=["DISLIKE"], counter_fragment_ids=[]))
        for i, code in enumerate(["LIKE"] * 5 + ["DISLIKE"] * 4):
            text = f"Відповідь номер {i} про дропи"
            r = RespondentRow(project_id=pid, code=f"D{i}", source_type="interview")
            s.add(r)
            s.flush()
            f = FragmentRow(project_id=pid, respondent_id=r.id, code=f"D{i}-1", source_type="interview", text=text)
            s.add(f)
            s.flush()
            s.add(CodeAssignmentRow(project_id=pid, fragment_id=f.id, fragment_code=f.code, respondent=r.code, source_type="interview",
                                    code_id=code, quote=text, verbatim=True, verified_source=True, stance="for"))
        s.commit()
        build_signals(s, pid)
        sig = signal_rows(s, pid)[0]
        assert sig.n_respondents == 5 and len(sig.counter_evidence) == 4
        assert sig.counter_share > 0.4


def test_denying_the_opposite_is_support():
    t = ThemeRow(code_ids=["LIKE"], opposing_code_ids=["DISLIKE"])
    assert [side(t, "LIKE", "for"), side(t, "LIKE", "against"), side(t, "DISLIKE", "for"), side(t, "DISLIKE", "against"), side(t, "X", "for")] \
        == ["for", "against", "against", "for", None]
