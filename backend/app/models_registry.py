"""Імпорт таблиць усіх модулів, щоб Base.metadata знала про них перед create_all, і підготовка схеми бази."""
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

from app.modules.analysis.infrastructure import models as _analysis  # noqa: F401
from app.modules.brandbook.infrastructure import models as _brandbook  # noqa: F401
from app.modules.coding.infrastructure import models as _coding  # noqa: F401
from app.modules.collection.infrastructure import models as _collection  # noqa: F401
from app.modules.competitors.application import commands as _competitors  # noqa: F401
from app.modules.finance.infrastructure import models as _finance  # noqa: F401
from app.modules.ideas.application import commands as _ideas  # noqa: F401
from app.modules.identity.infrastructure import models as _identity  # noqa: F401
from app.modules.ingestion.infrastructure import models as _ingestion  # noqa: F401
from app.modules.journey.infrastructure import models as _journey  # noqa: F401
from app.modules.knowledge.application import commands as _knowledge  # noqa: F401
from app.modules.llm.infrastructure import models as _llm  # noqa: F401
from app.modules.orchestration.application import commands as _orchestration  # noqa: F401
from app.modules.prioritization.infrastructure import models as _prioritization  # noqa: F401
from app.modules.projects.infrastructure import models as _projects  # noqa: F401
from app.modules.quant.application import commands as _quant  # noqa: F401
from app.modules.research.application import commands as _research, literature as _literature  # noqa: F401
from app.modules.search.application import commands as _search  # noqa: F401
from app.modules.strategy.infrastructure import models as _strategy  # noqa: F401
from app.modules.survey_plan.infrastructure import models as _survey_plan  # noqa: F401
from app.shared import events as _events  # noqa: F401
from app.shared.db import Base, engine  # noqa: E402


# Колонки, додані до появи міграцій. Потрібні базам, створеним у перші тижні. Нове додаємо лише через Alembic.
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


BACKEND = Path(__file__).resolve().parents[1]


def _backup(url) -> None:
    """Копія файлу бази перед зміною схеми. Для PostgreSQL копію робить хостинг."""
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return
    source = Path(url.database)
    target = source.with_name(f"{source.stem}.before-{datetime.now():%Y%m%d-%H%M%S}{source.suffix}")
    with sqlite3.connect(source) as a, sqlite3.connect(target) as b:
        a.backup(b)
    logging.getLogger("sonar").info("Копію бази збережено: %s", target.name)


def init_db() -> None:
    """Нову базу створює за моделями, наявну доводить до поточної схеми міграціями Alembic."""
    from alembic import command
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import inspect, text

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    insp = inspect(engine)
    fresh = "projects" not in insp.get_table_names()
    with engine.connect() as conn:
        now = MigrationContext.configure(conn).get_current_revision()
    if fresh:
        Base.metadata.create_all(engine)
    elif now != head:
        _backup(engine.url)
        with engine.begin() as conn:
            for table, column, ddl in _ADDED_COLUMNS:
                if table in insp.get_table_names() and column not in {c["name"] for c in insp.get_columns(table)}:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    else:
        return
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        if fresh:
            command.stamp(cfg, "head")
        else:
            command.upgrade(cfg, "head")
