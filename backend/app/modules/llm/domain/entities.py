"""Сутності шлюзу до моделей: ціни, облік токенів, бюджет."""
from dataclasses import dataclass
from enum import Enum


class ModelRole(str, Enum):
    MAIN = "main"        # аудит, кодування, теми, альтернативи, чат
    SKEPTIC = "skeptic"  # незалежна перевірка на іншій моделі


# Ціни за мільйон токенів, $ (див. ТЗ, розділ «Модель: Claude API і бюджет»)
PRICES: dict[str, dict[str, float]] = {
    "claude-opus-5-6": {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20},
    "claude-sonnet-5-6": {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.10},
}


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0

    def cost_usd(self, model: str) -> float:
        p = PRICES.get(model, PRICES["claude-opus-5-6"])
        return (
            self.input_tokens * p["input"]
            + self.output_tokens * p["output"]
            + self.cache_write_tokens * p["cache_write"]
            + self.cache_read_tokens * p["cache_read"]
        ) / 1_000_000


@dataclass(frozen=True)
class LLMResult:
    parsed: object | None
    text: str
    usage: Usage
    model: str
    stop_reason: str


class BudgetExceeded(RuntimeError):
    """Ліміт витрат досягнуто: конвеєр ставиться на паузу з чекпойнтом."""


class LLMOutputError(RuntimeError):
    """Модель двічі не дала відповіді, що проходить схему, або відмовила."""


class LLMUnavailable(RuntimeError):
    """Сервіс моделі не відповів: мережа, ліміт запитів чи ключ. Етап можна повторити."""
