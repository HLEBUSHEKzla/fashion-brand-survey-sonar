# research

## Призначення

Пошук в інтернеті через серверний інструмент `web_search` Claude, не більше 4 запитів за раз. Кожне джерело отримує оцінку надійності. Джерела без `http` в адресі відкидаються. Знайдене зберігається окремо і не стає доказом сигналу.

## Сутності

- `search_runs` (`SearchRunRow`, у `application/commands.py`): `id`, `project_id`, `query`, `summary`, `sources` (`title`, `url`, `claim`, `reliability`, `reason`), `status`, `created_at`.
- `external_evidence`: дослідження з відкритих каталогів, звірені з висновком: підтримує, суперечить чи про інше, з дослівною цитатою з анотації.

## Публічний API (`api.py`)

- `search(s, project_id, query) -> dict`, `runs(s, project_id)`
- `targets` (що варто звірити), `estimate` (ціна до запуску), `check`, `literature`

Каталог наукових праць — OpenAlex (з `OPENALEX_API_KEY`), запасний — Crossref. Crossref також підтверджує, що праця існує і її не відкликано. Знайдене дослідження ніколи не піднімає рівень висновку саме.

## Приватність

Запит перевіряє `domain/query.py`: імена учасників, назва бренду, числа й уривки з текстів засновників назовні не йдуть, зокрема у відмінках і латиницею. Якщо один із двох запитів («за» чи «проти») не пройшов, не відправляється жоден: половина звірки вводила б в оману.

## Події

Публікує `ExternalEvidenceChecked`. Слухає `ClaimReworded`. Питає `PrivateTexts`. Відповідає на `JourneyFacts` і `ExternalContradictions`.

## Залежності

`llm`, `identity` (HTTP), `shared`.

## Приклад

```python
search(s, pid, "ціни на дощовики в Україні")
```
