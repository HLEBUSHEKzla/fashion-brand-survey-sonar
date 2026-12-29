"""Шлях створення бренду: нові таблиці, категорія проєкту, платформа."""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

NEW_TABLES = ["journey_answers", "journey_meetings", "journey_decisions", "journey_hints", "journey_findings", "journey_checks", "journey_sheets",
              "forecasts", "behavior_tests", "imports", "external_evidence", "brand_names", "brand_platforms", "brand_drafts", "finance_models", "collection_items", "item_tests", "images", "need_links", "sales_snapshots"]
NEW_COLUMNS = [
    ("projects", sa.Column("category", sa.String(120), server_default="")),
    ("projects", sa.Column("platform", sa.Text(), server_default="")),
    ("respondents", sa.Column("audience", sa.String(12), server_default="")),
    ("respondents", sa.Column("seconds", sa.Float(), nullable=True)),
    ("respondents", sa.Column("versions", sa.JSON(), nullable=True)),
    ("signals", sa.Column("claim_kind", sa.String(12), server_default="")),
    ("competitors", sa.Column("facts", sa.JSON(), nullable=True)),
    ("signals", sa.Column("kind_by", sa.String(12), server_default="")),
]
# Старі позначки «поведінковий тест пройдено» не мали порога, тому переходять як «даних замало»
OLD_KINDS = {"preorder": 6, "sales": 6, "clicks": 5, "waitlist": 5}
LEVELS = {1: "гіпотеза", 2: "сигнал", 3: "підтверджено"}


def _carry_old_marks(bind) -> None:
    signals = sa.table("signals", sa.column("id", sa.Integer), sa.column("project_id", sa.Integer), sa.column("claim", sa.Text), sa.column("level", sa.Integer),
                       sa.column("level_label", sa.String), sa.column("reasons", sa.JSON), sa.column("extra", sa.JSON),
                       sa.column("n_respondents", sa.Integer), sa.column("source_types", sa.JSON))
    tests = sa.table("behavior_tests", *(sa.column(c) for c in ("project_id", "claim", "rung", "audience", "what", "seen", "outcome", "note", "by")))
    for x in bind.execute(sa.select(signals)).mappings().all():
        extra = dict(x["extra"] or {})
        old = extra.pop("behavior", None)
        if not old:
            continue
        bind.execute(tests.insert().values(project_id=x["project_id"], claim=x["claim"], rung=OLD_KINDS.get(old.get("kind"), 5), audience="",
                                           what=old.get("description", ""), seen=old.get("n"), outcome="few",
                                           note="Перенесено без порога. Запишіть новий тест із порогом до даних.", by=old.get("by", "")))
        types = set(x["source_types"] or [])
        both = bool({"form", "survey"} & types) and bool({"interview", "transcript"} & types)
        level = 1 if x["n_respondents"] < 3 else 3 if both else 2
        extra["words_level"] = level
        bind.execute(signals.update().where(signals.c.id == x["id"]).values(
            level=level, level_label=LEVELS[level], extra=extra,
            reasons=[*(x["reasons"] or []), "Стару позначку про вчинок перенесено без порога: даних замало, рівень знову тримається на словах."]))


def upgrade() -> None:
    from app.models_registry import Base

    bind = op.get_bind()
    insp = sa.inspect(bind)
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[t] for t in NEW_TABLES], checkfirst=True)
    for table, column in NEW_COLUMNS:
        if column.name not in {c["name"] for c in insp.get_columns(table)}:
            op.add_column(table, column)
    _carry_old_marks(bind)


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    for table, column in reversed(NEW_COLUMNS):
        with op.batch_alter_table(table) as batch:
            batch.drop_column(column.name)
