# orchestration

## Призначення

Конвеєр етапів як граф LangGraph (`application/graph.py`) з чекпойнтами `SqliteSaver`. Вузли графа є етапами, після чотирьох із них стоять ворота з `interrupt()`: перевірка даних, затвердження кодбука, прийняття сигналів, вибір альтернативи.

Етапи: `audit`, `ingest`, `codebook`, `coding`, `reliability`, `themes` (теми, спростування, сигнали), `insights`, `skeptic` (разом з відповідністю бренду і гіпотезами), `alternatives`, `wave2`.

Конвеєр працює у фоновому потоці. Виконаний етап повторно не запускається. Ліміт бюджету ставить конвеєр на паузу (`paused`), помилка дає `failed`, наступний запуск продовжує з чекпойнта. `reset_from` скидає етап і всі наступні та починає новий потік графа. Рішення, прийняті до повторного виконання етапу, не рахуються. Вибір `rebuild` на кодбуку повертає граф до вузла `codebook`, `stop` завершує прогін.

Рішення людини мають автора і причину (від 5 символів). Журнал не редагується, пізніше дописується лише поле `outcome`.

## Сутності

- `pipeline_runs` (`PipelineRunRow`): `id`, `project_id`, `status` (idle, running, waiting, paused, failed, done), `stages`, `waiting_gate`, `generation`, `error`, `updated_at`.
- `human_decisions` (`HumanDecisionRow`): `id`, `project_id`, `gate`, `choice`, `reason`, `user_id`, `user_name`, `own_opinion`, `outcome`, `created_at`.

Обидві описані в `application/commands.py`. Чекпойнти графа лежать окремо, у файлі `checkpoint_path` (за замовчуванням `checkpoints.db`).

## Публічний API (`api.py`)

- `start(project_id) -> bool`, `is_running(project_id)`, `state(s, project_id)`
- `decide(s, project_id, gate, choice, reason, user_id, user_name, own_opinion="")`
- `decisions(s, project_id)`, `save_outcome(s, project_id, decision_id, outcome)`
- `reset_from(s, project_id, stage_key)`, `estimate(s, project_id)` (груба вилка вартості)
- `load_demo(s, project_id)`, `STAGES`, `GATES`

## Події

Слухає `ProjectDeleting`: видаляє чекпойнти графа проєкту.

## Залежності

`survey_plan`, `ingestion`, `coding`, `analysis`, `prioritization`, `strategy`, `quant`, `competitors`, `projects` (демо-набір), `knowledge` (демо-набір), `llm`, `identity` (HTTP), `shared`. Бібліотека `langgraph`.

## Приклад

```python
start(pid)  # до наступної точки рішення
decide(s, pid, "codebook", "approve", "коди перевірені", uid, name)
start(pid)  # далі
```
