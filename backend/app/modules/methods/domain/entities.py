"""Сутності реєстру методик. Без залежностей від фреймворків."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceRef:
    """Першоджерело методики."""

    title: str
    url: str


@dataclass(frozen=True)
class Method:
    """Методика з реєстру.

    `verified=False` означає позначку «звірити»: значення взято з вторинних
    джерел і перед релізом його треба перевірити за повним текстом.
    """

    method_id: str
    name: str
    purpose: str
    source_title: str
    source_url: str
    params: dict[str, Any] = field(default_factory=dict)
    thresholds: dict[str, Any] = field(default_factory=dict)
    verified: bool = True
    version: str = "1.0"
    notes: str = ""
    conditions: str = ""  # без цього числа не показуємо

    @property
    def example(self) -> str:
        return self.params.get("example", "")

    @property
    def source(self) -> SourceRef:
        return SourceRef(self.source_title, self.source_url)
