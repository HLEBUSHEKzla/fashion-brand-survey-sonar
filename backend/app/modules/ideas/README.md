# ideas

## Призначення

Банк ідей. Ідею оцінюють проти сигналів, ДНК бренду, конкурентів і бази знань: які сигнали її підтримують і які суперечать, pre-mortem, найдешевший тест. До оцінки код додає цитати респондентів із названих сигналів. Оцінки «добре чи погано» немає, рішення за людиною.

Статуси: `new`, `testing`, `confirmed`, `rejected`. Для `testing` потрібен записаний поріг успіху, для `confirmed` і `rejected` результат тесту. Зміна назви чи опису скидає стару оцінку.

## Сутності

- `ideas` (`IdeaRow`, у `application/commands.py`): `id`, `project_id`, `title`, `description`, `author`, `assessment`, `status`, `test_threshold`, `test_result`, `created_at`.

## Публічний API (`api.py`)

- `add(s, project_id, title, description, author)`, `assess(s, project_id, idea_id)`, `update`, `remove`, `listing`, `out`

## Події

Не публікує і не слухає.

## Залежності

`prioritization`, `competitors`, `knowledge`, `projects`, `llm`, `identity` (HTTP), `shared`.

## Приклад

```python
assess(s, pid, add(s, pid, "Замінні ноги", "...", "команда").id)
```
