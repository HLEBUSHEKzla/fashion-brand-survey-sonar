# competitors

## Призначення

Конкуренти з рівнем ринку: `mass` (масмаркет), `mid` (середній), `niche` (нішевий локальний), `premium`, `luxury`. Профіль враховує рівень, щоб люкс не порівнювали з масмаркетом напряму. За `web=True` факти спершу шукаються в інтернеті через `research`. Карта позиціонування (самовираження проти ціни) показує оцінки моделі, а не вимірювання.

## Сутності

- `competitors` (`CompetitorRow`, описана в `application/commands.py`): `id`, `project_id`, `name`, `tier`, `url`, `notes`, `profile` (JSON).

## Публічний API (`api.py`)

- `add(s, project_id, name, tier, url="", notes="")`, `update`, `remove`
- `analyze(s, project_id, competitor_id, web=False) -> dict`
- `listing`, `out`, `positioning_map`, `TIERS`

## Події

Не публікує і не слухає.

## Залежності

`projects`, `research`, `llm`, `identity` (HTTP), `shared`.

## Приклад

```python
analyze(s, pid, add(s, pid, "Бренд", "niche").id, web=False)
```
