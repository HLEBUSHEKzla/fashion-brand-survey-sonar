# reporting

## Призначення

Звіт у Markdown і таблиці CSV. Звіт містить межі даних, аудит плану, кодбук, стабілізацію кодів, сигнали з рівнями, частками, довірою й цитатами, гіпотези, сегменти, розриви слів і дій, перевірку NMF, альтернативи, другу хвилю і журнал рішень. Таблиці CSV: `signals`, `kano`, `decisions`, `codings`, `alternatives`. Клітинки, що починаються з `=`, `+`, `-`, `@`, екрануються, щоб не виконувалися як формули.

## Сутності

Власних таблиць немає.

## Публічний API (`api.py`)

- `report_markdown(s, project_id) -> str`
- `table_csv(s, project_id, name) -> bytes`, `TABLES`

## Події

Не публікує і не слухає.

## Залежності

`analysis`, `coding`, `ingestion`, `orchestration`, `prioritization`, `projects`, `quant`, `strategy`, `survey_plan`, `identity` (HTTP), `shared`.

## Приклад

```python
with open("report.md", "w", encoding="utf-8") as f:
    f.write(report_markdown(s, pid))
```
