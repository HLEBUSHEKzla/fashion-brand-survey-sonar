# knowledge

## Призначення

База знань: нотатки про ринок, звіти, думки команди, дані продажів. Типи документів: `internal`, `external`, `expert`, `sales`. Документ із тією самою назвою отримує нову версію. Перевірка ділить документ на твердження і звіряє кожне з корпусом: `supported`, `contradicted`, `not_covered`, `needs_source`. Неіснуючі id фрагментів код відкидає. База знань є контекстом, а не доказом сигналу.

Завантаження файлів: pdf, docx, xlsx, md, txt, csv, до 10 МБ, у текст потрапляє до 100 000 символів.

## Сутності

- `kb_documents` (`DocumentRow`, у `application/commands.py`): `id`, `project_id`, `title`, `text`, `kind`, `version`, `claims`, `checked_at`, `created_at`.

## Публічний API (`api.py`)

- `add_document(s, project_id, title, text, kind="internal")`
- `check_document(s, project_id, doc_id)`
- `documents(s, project_id)`, `context_text(s, project_id, limit=6000)`, `remove_document`
- `KINDS`

## Події

Не публікує і не слухає.

## Залежності

`search` (корпус), `llm`, `identity` (HTTP), `shared`.

## Приклад

```python
check_document(s, pid, add_document(s, pid, "ринок", text, "external").id)
```
