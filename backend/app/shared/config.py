"""Налаштування застосунку з .env.

Секрети (ключ Anthropic, секрет JWT) читаються тільки звідси і ніде не логуються.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    anthropic_api_key: str = ""
    # Адреса API задається явно: SDK інакше підхопить ANTHROPIC_BASE_URL із середовища
    claude_base_url: str = "https://api.anthropic.com"
    database_url: str = f"sqlite:///{(ROOT_DIR / 'sonar.db').as_posix()}"

    jwt_secret: str = "change-me"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    # Моделі: основна і незалежна для скептика (див. ТЗ, «Модель: Claude API і бюджет»)
    model_main: str = "claude-opus-5-6"
    model_skeptic: str = "claude-sonnet-5-6"

    # Жорсткі ліміти бюджету в доларах
    budget_project_usd: float = 50.0
    budget_run_usd: float = 8.0
    budget_alert_share: float = 0.8

    # fake — записані відповіді без звернень до API (тести, CI)
    llm_mode: str = "live"

    # трасування в LangSmith: лише токени, ціна і статуси, без текстів
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "sonar"

    # каталог наукових праць OpenAlex; без ключа шукаємо в Crossref
    openalex_api_key: str = ""

    # запитів за хвилину з однієї адреси: вхід і дії, що викликають модель
    rate_login: int = 10
    rate_paid: int = 30

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    seed_file: str = str(ROOT_DIR / "backend" / "seed" / "demo_users.json")
    checkpoint_path: str = str(ROOT_DIR / "checkpoints.db")  # чекпойнти графа LangGraph


@lru_cache
def get_settings() -> Settings:
    return Settings()
