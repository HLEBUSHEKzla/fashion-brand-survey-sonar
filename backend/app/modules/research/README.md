# research

## Призначення

Пошук в інтернеті через серверний інструмент `web_search` Claude, не більше 4 запитів за раз. Кожне джерело отримує оцінку надійності. Джерела без `http` в адресі відкидаються. Знайдене зберігається окремо і не стає доказом сигналу.

## Сутності

- `search_runs` (`SearchRunRow`, у `application/commands.py`): `id`, `project_id`, `query`, `summary`, `sources` (`title`, `url`, `claim`, `reliability`, `reason`), `status`, `created_at`.

## Публічний API (`api.py`)

- `search(s, project_id, query) -> dict`, `runs(s, project_id)`

## Події

Не публікує і не слухає.

## Залежності

`llm`, `identity` (HTTP), `shared`.

## Приклад

```python
search(s, pid, "ціни на колготки з принтом в Україні")
```
