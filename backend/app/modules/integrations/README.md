# integrations

## Призначення

Зовнішні сервіси. Зараз лише Google Таблиці через експорт у CSV за посиланням з доступом на перегляд, без OAuth.

## Сутності

Власних таблиць немає.

## Публічний API (`api.py`)

- `sheet_csv_url(url) -> str` (`ValueError`, якщо це не посилання на Google Таблицю)
- `fetch_sheet_csv(url) -> bytes` (`ValueError`, якщо таблиця недоступна)

## Події

Не публікує і не слухає.

## Залежності

Інших модулів не імпортує. Зовнішня бібліотека `httpx`.

## Приклад

```python
import_file(s, pid, "google_sheet.csv", fetch_sheet_csv(url), qidx)
```
