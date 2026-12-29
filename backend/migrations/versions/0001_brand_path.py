"""Шлях створення бренду: нові таблиці, категорія проєкту, платформа."""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

NEW_TABLES = ["journey_answers", "journey_meetings", "journey_decisions", "journey_hints", "journey_findings", "journey_checks", "journey_sheets",
              "forecasts"]
NEW_COLUMNS = [
    ("projects", sa.Column("category", sa.String(120), server_default="")),
    ("projects", sa.Column("platform", sa.Text(), server_default="")),
]


def upgrade() -> None:
    from app.models_registry import Base

    bind = op.get_bind()
    insp = sa.inspect(bind)
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[t] for t in NEW_TABLES], checkfirst=True)
    for table, column in NEW_COLUMNS:
        if column.name not in {c["name"] for c in insp.get_columns(table)}:
            op.add_column(table, column)


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    for table, column in reversed(NEW_COLUMNS):
        with op.batch_alter_table(table) as batch:
            batch.drop_column(column.name)
