# search

## Призначення

Чат з дослідженням. Весь знеособлений корпус іде в контекст моделі з кешем замість RAG. Код перевіряє цитати на дослівність і ставить кожній `verified`. Непідтверджена цитата лишається у відповіді з `verified: false`. Друга модель перевіряє, чи твердження випливає з названих фрагментів, з цього рахується faithfulness. Твердження без фрагментів вважається непідтвердженим. У запит ідуть 4 останні репліки користувача. Повнотекстовий пошук по фрагментах живе в `ingestion.fragments(q=...)`.

## Сутності

- `chat_messages` (`ChatMessageRow`, у `application/commands.py`): `id`, `project_id`, `user_id`, `question`, `answer`, `citations`, `insufficient`, `respondents`, `faithfulness`, `created_at`.

## Публічний API (`api.py`)

- `ask(s, project_id, user_id, question) -> dict`
- `history(s, project_id, user_id)`
- `corpus_context(s, project_id) -> (text, by_code)`

## Події

Не публікує і не слухає.

## Залежності

`ingestion`, `llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
ask(s, pid, uid, "Що кажуть про посадку?")["citations"]
```
