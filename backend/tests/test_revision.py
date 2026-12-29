"""Пам'ять розрахунків не має віддавати застаріле."""
from sqlalchemy import text

from app.modules.projects.infrastructure.models import ProjectRow
from app.shared.db import SessionLocal
from app.shared.revision import until_written

calls = []


@until_written
def names(s, tag):
    calls.append(tag)
    return [p.name for p in s.query(ProjectRow).order_by(ProjectRow.id)]


def test_kept_until_someone_writes(client):
    calls.clear()
    with SessionLocal() as s:
        first = names(s, "a")
        first.append("зіпсували свою копію")
        assert names(s, "a") == first[:-1] and calls == ["a"]
        s.add(ProjectRow(name="Нова назва"))  # ще без commit і навіть без flush
        assert "Нова назва" in names(s, "a") and calls == ["a", "a"]
        s.rollback()
        assert "Нова назва" not in names(s, "a")


def test_another_session_and_raw_sql_are_seen(client):
    with SessionLocal() as a, SessionLocal() as b:
        before = names(a, "b")
        b.add(ProjectRow(name="З іншої сесії"))
        b.commit()
        assert len(names(a, "b")) == len(before) + 1
        b.execute(text("DELETE FROM projects WHERE name = 'З іншої сесії'"))
        b.commit()
        a.rollback()
        assert names(a, "b") == before
