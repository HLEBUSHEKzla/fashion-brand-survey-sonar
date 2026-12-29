"""Alembic працює на з'єднанні застосунку, а з командного рядка на базі з налаштувань."""
from alembic import context

from app.models_registry import Base, engine


def run(connection) -> None:
    # render_as_batch потрібен SQLite: змінювати стовпці на місці він не вміє
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


given = context.config.attributes.get("connection")
if given is not None:
    run(given)
else:
    with engine.begin() as conn:
        run(conn)
