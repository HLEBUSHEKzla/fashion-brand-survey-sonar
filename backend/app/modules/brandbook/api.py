"""Публічний фасад brandbook: платформа з версіями, назви, портрети, перевірка текстів, книга."""
from app.modules.brandbook.application import path_facts as _path_facts  # noqa: F401
from app.modules.brandbook.application.book import book, book_docx, circle, prism
from app.modules.brandbook.application.check import check_text
from app.modules.brandbook.application.drafts import doubts, people, propositions
from app.modules.brandbook.application.names import listing as names
from app.modules.brandbook.application.platform import rules

__all__ = ["book", "book_docx", "circle", "prism", "check_text", "doubts", "people", "propositions", "names", "rules"]
