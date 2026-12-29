# journey

## Призначення

Шлях створення бренду: вісім зустрічей і три кроки після них. Кожен готується сам, потім команда проходить теми разом, кожна тема закінчується рішенням. Модуль зберігає відповіді, рішення й прогнози, рахує стан кроку і показує вказівки.

Зміст лежить у `templates/`, а не в коді: `step01.yaml` … `step11.yaml`, `packs/*.yaml` (категорії й ситуації), `dependencies.yaml` (що від чого залежить), `calendar.yaml` (дні пам'яті). Файл перевіряється під час запуску, помилка в ньому не дає серверу стартувати.

Правила, на яких усе тримається:

- Стан кроку рахує код (`application/state.py`). Поставити його руками не можна.
- Чужу відповідь сервер віддає лише після власної. Закриту бачить тільки автор, у модель вона не йде.
- Вказівка з позначкою `code` — це умова над фактами (`domain/expr.py`). Дозволено лише порівняння, логіку й арифметику. Поряд з умовою лежать два приклади, `shows` і `hides`, вони ж тести.
- Вказівка від моделі живе, доки її дослівна цитата є в матеріалах кроку.
- Відхилена вказівка повертається, коли змінилися числа, на яких вона трималася.
- Змінене рішення позначає залежні «перегляньте», але нічого не переписує.

## Сутності

`journey_answers`, `journey_meetings`, `journey_decisions` (з версіями), `journey_hints` (відхилені з причиною), `journey_findings` і `journey_checks` (що помітила модель і на яких матеріалах), `journey_sheets` (прості таблиці кроків), `forecasts`.

## Публічний API (`api.py`)

- Відповіді: `values_of`, `visible`, `votes`, `participants`, `is_host`, `forecast_made`
- Рішення: `by_slot`, `current_decisions`, `history`, `mark_changed(s, project_id, key, because)`
- Таблиці: `sheet`, `sheet_view`, `put_sheet`
- Факти: `gather_facts`, `short_list`
- Прогнози: `add_forecast`, `forecasts`
- Слова й числа українською: `number`, `plural`, `counted`

## Події

Публікує: `JourneyAnswersSent`, `MeetingStarting`, `HypothesisProposed` (тему завершили кнопкою «Перевіримо»), `JourneyDecided`, `JourneySheetChanged`.

Питає через `events.collect`, не знаючи, хто відповість:

| Запит | Що повертає модуль |
| --- | --- |
| `JourneyFacts` | словник фактів для умов вказівок |
| `JourneyTexts` | `{"texts": [{"title", "text"}]}` — матеріали кроку для моделі |
| `JourneyEvidence` | `{"for": […], "against": […], "margins": […]}` для точки рішення |

## Залежності

`projects`, `identity`, `methods`, `llm`, `shared`. Предметних модулів не імпортує, за цим стежить import-linter.

## Приклад

```python
from app.shared.events import answer

answer("JourneyFacts", lambda s, p: {"competitors": len(listing(s, p["project_id"]))})
```
