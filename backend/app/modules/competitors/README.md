# competitors

## Призначення

Конкуренти з рівнем ринку: `mass` (масмаркет), `mid` (середній), `niche` (нішевий локальний), `premium`, `luxury`. Профіль враховує рівень, щоб люкс не порівнювали з масмаркетом напряму. За `web=True` факти спершу шукаються в інтернеті через `research`. Карта позиціонування (самовираження проти ціни) показує оцінки моделі, а не вимірювання.

## Сутності

- `competitors` (`CompetitorRow`, описана в `application/commands.py`): `id`, `project_id`, `name`, `tier`, `url`, `notes`, `profile` (JSON), `facts` (ціни за категоріями, розпродане, відгуки, сильне, слабке, що взяти собі).

## Публічний API (`api.py`)

- `add(s, project_id, name, tier, url="", notes="")`, `update`, `remove`
- `analyze(s, project_id, competitor_id, web=False) -> dict`
- ціни й розпродане: таблиця `POST /competitors/import`, карта цін `GET /competitors/prices`
- `listing`, `out`, `positioning_map`, `TIERS`

## Події

Відповідає на `JourneyFacts` і `JourneyTexts`.

## Залежності

`projects`, `research`, `llm`, `identity` (HTTP), `shared`.

## Приклад

```python
analyze(s, pid, add(s, pid, "Бренд", "niche").id, web=False)
```
