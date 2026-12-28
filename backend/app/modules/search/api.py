"""Публічний фасад search: повнотекстовий пошук (через ingestion) і чат з дослідженням."""
from app.modules.search.application.commands import ask, corpus_context, history

__all__ = ["ask", "history", "corpus_context"]
