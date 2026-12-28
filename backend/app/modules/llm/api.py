"""Публічний фасад модуля llm. Інші модулі імпортують тільки звідси."""
from functools import lru_cache

from app.modules.llm.application.commands import LLMGateway, documents_block
from app.modules.llm.domain.entities import BudgetExceeded, LLMOutputError, LLMResult, LLMUnavailable, ModelRole
from app.shared.config import get_settings

__all__ = ["get_gateway", "set_gateway", "documents_block", "BudgetExceeded", "LLMOutputError", "LLMResult", "LLMUnavailable", "ModelRole"]

_override: LLMGateway | None = None


@lru_cache
def _default_gateway() -> LLMGateway:
    # Factory: вибір адаптера залежно від налаштувань
    settings = get_settings()
    if settings.llm_mode == "fake":
        from app.modules.llm.infrastructure.adapters.offline import offline_llm

        return LLMGateway(offline_llm(), settings)
    from app.modules.llm.infrastructure.adapters.claude import ClaudeAdapter

    return LLMGateway(ClaudeAdapter(settings.anthropic_api_key, settings.claude_base_url), settings)


def get_gateway() -> LLMGateway:
    return _override or _default_gateway()


def set_gateway(gateway: LLMGateway | None) -> None:
    """Підміна шлюзу в тестах (фейковий клієнт з записаними відповідями)."""
    global _override
    _override = gateway
