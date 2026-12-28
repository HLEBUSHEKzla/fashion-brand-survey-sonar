"""Трасування в LangSmith, вимкнене за замовчуванням.

Назовні йдуть лише задача, модель, токени, ціна і статус. Тексти респондентів і промпти в трасу
не потрапляють: стороннього сервісу немає в згоді, яку дають учасники дослідження.
"""
import os
from contextlib import contextmanager

import langsmith

from app.shared.config import Settings


def configure(settings: Settings) -> bool:
    """LangSmith читає змінні оточення, а налаштування лежать у .env."""
    if not (settings.langsmith_tracing and settings.langsmith_api_key):
        return False
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    # граф трасується сам, тому ховаємо вміст і на рівні клієнта
    os.environ["LANGSMITH_HIDE_INPUTS"] = os.environ["LANGSMITH_HIDE_OUTPUTS"] = "true"
    return True


@contextmanager
def llm_trace(enabled: bool, *, task: str, model: str, effort: str, project_id: int | None, run_id: int | None):
    """Дає функцію, якій передають токени й ціну після виклику."""
    if not enabled:
        yield lambda **kw: None
        return
    with langsmith.trace(task, "llm", metadata={"ls_provider": "anthropic", "ls_model_name": model, "effort": effort,
                                                "project_id": project_id, "pipeline_run": run_id}) as run:
        yield lambda **kw: run.metadata.update(kw)
