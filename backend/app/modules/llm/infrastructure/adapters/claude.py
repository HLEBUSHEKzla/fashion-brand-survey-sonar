"""Адаптер Claude API через офіційний SDK anthropic."""
import anthropic
from pydantic import BaseModel

from app.modules.llm.domain.entities import LLMOutputError, LLMResult, LLMUnavailable, Usage

# Якщо модель відмовить через класифікатор безпеки, запит виконає резервна модель
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeAdapter:
    def __init__(self, api_key: str, base_url: str = "https://api.anthropic.com"):
        self._client = anthropic.Anthropic(api_key=api_key, base_url=base_url, max_retries=3, timeout=300)

    def count_tokens(self, model: str, text: str) -> int:
        return self._client.messages.count_tokens(model=model, messages=[{"role": "user", "content": text}]).input_tokens

    def complete(self, *, model, system, messages, schema, effort, max_tokens, task, tools=None) -> LLMResult:
        kwargs = dict(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            output_config={"effort": effort},
            betas=[_FALLBACK_BETA],
            fallbacks="default",
        )
        if tools:
            kwargs["tools"] = tools
        if schema is not None:
            try:
                resp = self._client.beta.messages.parse(output_format=schema, **kwargs)
            except ValueError as exc:  # обрізаний JSON
                raise LLMOutputError(f"{task}: не вдалося розібрати JSON: {exc}") from exc
            except anthropic.APIError as exc:
                raise LLMUnavailable(f"Claude API: {type(exc).__name__}") from exc
        else:
            try:
                resp = self._client.beta.messages.create(**kwargs)
            except anthropic.APIError as exc:
                raise LLMUnavailable(f"Claude API: {type(exc).__name__}") from exc

        u = resp.usage
        usage = Usage(
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        )
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        parsed = getattr(resp, "parsed_output", None) if schema is not None else None
        return LLMResult(parsed=parsed, text=text, usage=usage, model=resp.model, stop_reason=resp.stop_reason or "")
