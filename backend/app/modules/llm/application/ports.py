"""Порт до мовної моделі. Будь-яка реалізація (Claude API чи фейкова) замінює іншу."""
from typing import Protocol

from pydantic import BaseModel

from app.modules.llm.domain.entities import LLMResult


class LLMPort(Protocol):
    def complete(
        self,
        *,
        model: str,
        system: list[dict],
        messages: list[dict],
        schema: type[BaseModel] | None,
        effort: str,
        max_tokens: int,
        task: str,
        tools: list[dict] | None = None,
    ) -> LLMResult: ...
