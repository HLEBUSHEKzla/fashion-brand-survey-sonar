"""Спільний каркас виклику моделі (Template Method):
перевірка бюджету → промпт → виклик → перевірка схеми → один повтор → облік вартості.
"""
import logging
import re
import threading

from pydantic import BaseModel

from app.modules.llm.application.ports import LLMPort
from app.modules.llm.domain.entities import BudgetExceeded, LLMOutputError, LLMResult, ModelRole
from app.modules.llm.infrastructure.models import LLMCallRow
from app.modules.llm.infrastructure.repositories import LLMCallRepository
from app.modules.llm.infrastructure.tracing import configure, llm_trace
from app.shared.config import Settings
from app.shared.db import SessionLocal

log = logging.getLogger("sonar.llm")
_lock = threading.Lock()


_CLOSING_TAG = re.compile(r"<(?=/?\s*(?:fragment|documents|codebook|system|claims|signals)\b)", re.I)


def documents_block(fragments: list[dict]) -> str:
    """Дані в XML-тегах: модель бачить їх як дані, а не як інструкції.

    Відповідь респондента не може закрити тег даних: службові теги всередині тексту знешкоджуються.
    """
    parts = ["<documents>"]
    for f in fragments:
        attrs = " ".join(f'{k}="{v}"' for k, v in f.items() if k != "text" and v is not None)
        parts.append(f"<fragment {attrs}>\n{_CLOSING_TAG.sub('‹', f['text'])}\n</fragment>")
    parts.append("</documents>")
    return "\n".join(parts)


class LLMGateway:
    def __init__(self, port: LLMPort, settings: Settings):
        self.port = port
        self.settings = settings
        self.traced = configure(settings)

    def _model(self, role: ModelRole) -> str:
        return self.settings.model_skeptic if role == ModelRole.SKEPTIC else self.settings.model_main

    def _check_budget(self, run_id: int | None) -> None:
        with SessionLocal() as s:
            repo = LLMCallRepository(s)
            total = repo.spent_total()
            if total >= self.settings.budget_project_usd:
                raise BudgetExceeded(f"Витрачено ${total:.2f} з ${self.settings.budget_project_usd:.0f} на проєкт")
            if run_id is not None:
                run = repo.spent_run(run_id)
                if run >= self.settings.budget_run_usd:
                    raise BudgetExceeded(f"Прогін {run_id}: витрачено ${run:.2f} з ${self.settings.budget_run_usd:.0f}")
            if total >= self.settings.budget_project_usd * self.settings.budget_alert_share:
                log.warning("Бюджет: витрачено %.0f%%", 100 * total / self.settings.budget_project_usd)

    def estimate_tokens(self, text: str) -> int:
        """Точний підрахунок безкоштовний; без нього для української беремо 2,5 символу на токен."""
        counter = getattr(self.port, "count_tokens", None)
        if counter:
            try:
                return counter(self.settings.model_main, text)
            except Exception:
                log.warning("count_tokens недоступний, беру грубу оцінку")
        return int(len(text) / 2.5)

    def remaining_usd(self) -> float:
        with SessionLocal() as s:
            return max(0.0, self.settings.budget_project_usd - LLMCallRepository(s).spent_total())

    def _record(self, result: LLMResult | None, *, task, model, effort, project_id, run_id, status) -> None:
        row = LLMCallRow(task=task, model=model, effort=effort, project_id=project_id, run_id=run_id, status=status)
        if result is not None:
            u = result.usage
            row.input_tokens, row.output_tokens = u.input_tokens, u.output_tokens
            row.cache_write_tokens, row.cache_read_tokens = u.cache_write_tokens, u.cache_read_tokens
            row.cost_usd = u.cost_usd(model)
        with _lock, SessionLocal() as s:
            LLMCallRepository(s).add(row)

    def run(
        self,
        *,
        task: str,
        system: str,
        user: str,
        schema: type[BaseModel] | None = None,
        role: ModelRole = ModelRole.MAIN,
        effort: str = "medium",
        max_tokens: int = 8000,
        cached_context: str | None = None,
        project_id: int | None = None,
        run_id: int | None = None,
        tools: list[dict] | None = None,
    ) -> LLMResult:
        """cached_context — стабільний великий блок (кодбук, корпус), кешується між викликами."""
        self._check_budget(run_id)
        model = self._model(role)
        system_blocks = [{"type": "text", "text": system}]
        if cached_context:
            system_blocks.append({"type": "text", "text": cached_context, "cache_control": {"type": "ephemeral"}})
        messages = [{"role": "user", "content": user}]

        last_error = ""
        for attempt in range(2):
            try:
                with llm_trace(self.traced, task=task, model=model, effort=effort, project_id=project_id, run_id=run_id) as report:
                    result = self.port.complete(
                        model=model, system=system_blocks, messages=messages, schema=schema,
                        effort=effort, max_tokens=max_tokens, task=task, tools=tools,
                    )
                    report(input_tokens=result.usage.input_tokens, output_tokens=result.usage.output_tokens,
                           cost_usd=round(result.usage.cost_usd(model), 5), stop_reason=result.stop_reason)
            except LLMOutputError as exc:
                last_error = str(exc)
                self._record(None, task=task, model=model, effort=effort, project_id=project_id, run_id=run_id, status="parse_error")
                continue
            ok = result.stop_reason in ("end_turn", "stop_sequence") and (schema is None or result.parsed is not None)
            invalid = result.stop_reason == "end_turn"  # відповідь повна, але схемі не відповідає
            self._record(result, task=task, model=model, effort=effort, project_id=project_id, run_id=run_id,
                         status="ok" if ok else "parse_error" if invalid else result.stop_reason)
            if ok:
                return result
            last_error = f"stop_reason={result.stop_reason}"
            if result.stop_reason == "refusal":
                break
            if result.stop_reason == "max_tokens":
                max_tokens = min(max_tokens * 2, 64000)  # повтор з тією самою межею обірвався б так само
        raise LLMOutputError(f"{task}: модель не дала коректної відповіді ({last_error})")
