"""Фейковий клієнт для тестів і CI: віддає записані відповіді, до API не звертається."""
from collections.abc import Callable

from pydantic import BaseModel

from app.modules.llm.domain.entities import LLMResult, Usage

Responder = Callable[[list[dict], list[dict]], dict | str]


class FakeLLM:
    def __init__(self, responders: dict[str, Responder] | None = None, usage: Usage | None = None):
        self.responders: dict[str, Responder] = responders or {}
        self.usage = usage if usage is not None else Usage(100, 50)
        self.calls: list[dict] = []

    def on(self, task: str, responder: Responder) -> "FakeLLM":
        self.responders[task] = responder
        return self

    def complete(self, *, model, system, messages, schema, effort, max_tokens, task, tools=None) -> LLMResult:
        self.calls.append({"task": task, "model": model, "messages": messages, "system": system})
        if task not in self.responders:
            raise KeyError(f"FakeLLM: немає записаної відповіді для задачі «{task}»")
        out = self.responders[task](messages, system)
        if schema is not None:
            parsed: BaseModel = schema.model_validate(out)
            return LLMResult(parsed=parsed, text=parsed.model_dump_json(), usage=self.usage, model=model, stop_reason="end_turn")
        return LLMResult(parsed=None, text=str(out), usage=self.usage, model=model, stop_reason="end_turn")
