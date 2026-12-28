# quant

## Призначення

Друга, кількісна хвиля. Модель складає анкету (потреби для Opportunity, Кано, MaxDiff, Van Westendorp) за сигналами й альтернативами. Семантичний диференціал береться з естетичних осей глибинного шару. План показів MaxDiff (3 версії) і колонки CSV будує код, результати рахує `methods`.

Повністю однакові анкети враховуються раз. Цінові відповіді, що не зростають, вилучаються. Правка анкети скидає результати, а критерії рішення треба записати до них. Синтетичні відповіді позначаються і на рівні сигналів не впливають. Для справжніх відповідей Кано впливає на сигнал лише за n ≥ 30 і значущої різниці категорій. Синтетичні персони (`run_pilot`) перевіряють тільки зрозумілість анкети.

## Сутності

- `wave2` (`Wave2Row`, у `application/commands.py`): `id`, `project_id`, `questionnaire`, `results`, `updated_at`.

## Публічний API (`api.py`)

- `build_questionnaire(s, project_id, run_id=None)`, `update_questionnaire`, `set_target`, `run_pilot`
- `import_results(s, project_id, data, synthetic=False)`, `demo_results_csv(s, project_id)`
- `questionnaire_markdown`, `wave2`

## Події

Публікує `WaveResultsImported` (підписників немає, сигнали оновлюються прямим викликом `apply_wave2`).

## Залежності

`prioritization`, `strategy`, `analysis`, `llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
with open("wave2.csv", "rb") as f:
    import_results(s, pid, f.read())
```
