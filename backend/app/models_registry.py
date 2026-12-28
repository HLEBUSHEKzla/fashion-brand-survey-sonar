"""Імпорт таблиць усіх модулів, щоб Base.metadata знала про них перед create_all."""
from app.modules.analysis.infrastructure import models as _analysis  # noqa: F401
from app.modules.coding.infrastructure import models as _coding  # noqa: F401
from app.modules.competitors.application import commands as _competitors  # noqa: F401
from app.modules.ideas.application import commands as _ideas  # noqa: F401
from app.modules.identity.infrastructure import models as _identity  # noqa: F401
from app.modules.ingestion.infrastructure import models as _ingestion  # noqa: F401
from app.modules.knowledge.application import commands as _knowledge  # noqa: F401
from app.modules.llm.infrastructure import models as _llm  # noqa: F401
from app.modules.orchestration.application import commands as _orchestration  # noqa: F401
from app.modules.prioritization.infrastructure import models as _prioritization  # noqa: F401
from app.modules.projects.infrastructure import models as _projects  # noqa: F401
from app.modules.quant.application import commands as _quant  # noqa: F401
from app.modules.research.application import commands as _research  # noqa: F401
from app.modules.search.application import commands as _search  # noqa: F401
from app.modules.strategy.infrastructure import models as _strategy  # noqa: F401
from app.modules.survey_plan.infrastructure import models as _survey_plan  # noqa: F401
from app.shared import events as _events  # noqa: F401
from app.shared.db import Base, engine  # noqa: E402


# Колонки, додані після першого релізу схеми. Поки немає Alembic, додаємо їх при старті.
_ADDED_COLUMNS = [
    ("pipeline_runs", "generation", "INTEGER DEFAULT 1"),
    ("audit_findings", "status", "VARCHAR(12) DEFAULT 'open'"),
    ("audit_findings", "resolution", "TEXT DEFAULT ''"),
    ("code_assignments", "review", "VARCHAR(12) DEFAULT ''"),
    ("code_assignments", "confidence", "FLOAT DEFAULT 1"),
    ("code_assignments", "prompted", "BOOLEAN"),
    ("themes", "nmf_threshold", "FLOAT"),
    ("themes", "opposing_code_ids", "JSON"),
    ("signals", "extra", "JSON"),
    ("signals", "review", "JSON"),
    ("hypothesis_checks", "numbers", "JSON"),
    ("human_decisions", "own_opinion", "TEXT DEFAULT ''"),
    ("human_decisions", "outcome", "TEXT DEFAULT ''"),
    ("ideas", "status", "VARCHAR(12) DEFAULT 'new'"),
    ("ideas", "test_threshold", "TEXT DEFAULT ''"),
    ("ideas", "test_result", "TEXT DEFAULT ''"),
    ("kb_documents", "kind", "VARCHAR(12) DEFAULT 'internal'"),
]


def init_db() -> None:
    """Створює таблиці всіх модулів. Міграції Alembic додаються, коли схема стабілізується."""
    from sqlalchemy import inspect, text

    Base.metadata.create_all(engine)
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl in _ADDED_COLUMNS:
            if column not in {c["name"] for c in insp.get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
