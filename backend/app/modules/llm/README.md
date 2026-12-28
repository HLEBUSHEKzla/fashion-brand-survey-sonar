# llm

## Призначення

Спільний шлюз до моделей. Виклики Claude йдуть тут: перевірка бюджету, системний промпт і кешований контекст, структурований вивід за Pydantic-схемою, один повтор, якщо відповідь не пройшла перевірку (при відмові моделі повтору немає), журнал токенів і вартості.

Ліміти: `budget_project_usd` ($50) рахується по всіх записах журналу, тобто спільний на всі проєкти. `budget_run_usd` ($8) діє на один прогін конвеєра (`run_id`). Після 80% пишеться попередження. Перевірка відбувається перед викликом.

Ролі моделей: `MAIN` (`claude-opus-5-6`) і `SKEPTIC` (`claude-sonnet-5-6`) для незалежної перевірки.

## Сутності

- `llm_calls` (`LLMCallRow`): `id`, `project_id`, `run_id`, `task`, `model`, `effort`, `input_tokens`, `output_tokens`, `cache_write_tokens`, `cache_read_tokens`, `cost_usd`, `status`, `created_at`.
- `Usage`, `LLMResult`, `ModelRole`, ціни моделей у `domain/entities.py`.

## Публічний API (`api.py`)

- `get_gateway().run(task, system, user, schema=None, role=ModelRole.MAIN, effort="medium", max_tokens=8000, cached_context=None, project_id=None, run_id=None, tools=None) -> LLMResult`
- `get_gateway().estimate_tokens(text)`, `get_gateway().remaining_usd()`
- `documents_block(fragments) -> str`: фрагменти в XML-тегах як дані. Службові теги (`fragment`, `documents`, `codebook`, `system`, `claims`, `signals`) у тексті знешкоджуються: `<` замінюється на `‹`.
- `set_gateway(gateway)`: підміна в тестах.
- Винятки `BudgetExceeded` (HTTP 402), `LLMOutputError` і `LLMUnavailable` (HTTP 502).

Адаптери порту `LLMPort`: `ClaudeAdapter` (SDK anthropic, до 3 повторів мережі, таймаут 300 с, серверний fallback), `FakeLLM` (записані відповіді), `offline_llm()` (правила на ключових словах, `LLM_MODE=fake`).

Трасування в LangSmith (`tracing.py`) вмикається змінними `LANGSMITH_TRACING` і `LANGSMITH_API_KEY`. Передаються задача, модель, токени, ціна і статус. Промпти й тексти респондентів не передаються.

## Події

Не публікує і не слухає.

## Залежності

`shared`. HTTP-рівень бере `identity`. Предметних модулів не знає (перевіряє import-linter).

## Приклад

```python
res = get_gateway().run(task="coding.code", system=prompt, user=data, schema=CodingOut,
                        effort="low", cached_context=codebook_xml_text)
res.parsed  # екземпляр CodingOut
```
