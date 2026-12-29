# projects

## Призначення

Проєкт дослідження, ДНК бренду і цілі. При створенні проєкту додається перша хвиля. Друга, кількісна, живе в модулі `quant`. Видалити проєкт може власник, підтвердивши точну назву. Видаляються рядки всіх таблиць з `project_id`, крім `llm_calls`, бо бюджет спільний.

## Сутності

- `projects` (`ProjectRow`): `id`, `name`, `description`, `category` (що робить бренд, словами команди), `brand_dna`, `research_goals`, `created_at`.
- `waves` (`WaveRow`): `id`, `project_id`, `number`, `name`.

## Публічний API (`api.py`)

- `get_context(s, project_id) -> ProjectContext` (`id`, `name`, `brand_dna`, `research_goals`)
- `create_project(s, name, description="", category="")`
- `set_brand(s, project_id, brand_dna, research_goals)`
- `delete_project(s, project_id)`

## Події

Публікує `ProjectDeleting` (слухає `orchestration`).

## Залежності

`shared`. HTTP-рівень бере `identity`.

## Приклад

```python
ctx = get_context(s, pid)
prompt = f"<brand_dna>{ctx.brand_dna}</brand_dna>"
```
