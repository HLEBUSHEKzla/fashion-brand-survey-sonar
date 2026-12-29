"""Хто з опитаних наші: ознаки, бачення засновників, оцінки й суперечності."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NEW_TABLES = ["audience_choices", "vision_points", "founder_wishes", "point_clashes"]


def _columns() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns("behavior_tests")}


def upgrade() -> None:
    from app.models_registry import Base

    if "one_detail" not in _columns():
        op.add_column("behavior_tests", sa.Column("one_detail", sa.Boolean(), nullable=False, server_default=sa.false()))

    Base.metadata.create_all(op.get_bind(), tables=[Base.metadata.tables[t] for t in NEW_TABLES], checkfirst=True)


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    with op.batch_alter_table("behavior_tests") as batch:
        batch.drop_column("one_detail")
