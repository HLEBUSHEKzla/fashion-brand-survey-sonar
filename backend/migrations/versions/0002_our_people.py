"""Хто з опитаних наші: ознаки, бачення засновників, оцінки й суперечності."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NEW_TABLES = ["audience_choices", "vision_points", "founder_wishes", "point_clashes"]


def upgrade() -> None:
    from app.models_registry import Base

    Base.metadata.create_all(op.get_bind(), tables=[Base.metadata.tables[t] for t in NEW_TABLES], checkfirst=True)


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
