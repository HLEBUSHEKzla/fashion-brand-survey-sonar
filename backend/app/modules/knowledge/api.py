"""Публічний фасад knowledge."""
from app.modules.knowledge.application.commands import add_document, check_document, context_text, documents

__all__ = ["add_document", "check_document", "documents", "context_text"]
