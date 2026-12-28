# analysis

## Призначення

Теми, насичення і глибинний шар. Модель збирає теми з кодів, бачачи кількість різних респондентів, і має назвати протидокази. Тематична модель NMF на TF-IDF з лематизацією pymorphy3 не бачить кодів і перевіряє, чи ті самі фрагменти групуються без них. Збіг вважається підтримкою, лише якщо він більший за 95-й перцентиль збігу випадкових наборів того самого розміру (2000 наборів, проєктне рішення).

Крива нових кодів рахується по інтерв'ю та розшифровках, усереднюється за 500 випадковими порядками і враховує запропоновані коди поза кодбуком. Висновок будується лише від 6 розмов. Насичення ніколи не оголошується досягнутим (`reached: false`), бо кодбук складено з тих самих даних.

Глибинний шар (`insights`): сегменти, драбини цінностей, розриви між словами і поведінкою, лідери-користувачі, естетичні осі. Цитати перевіряє код. Сегмент без цитат щонайменше двох своїх людей відкидається, драбина потребує двох елементів, розрив має бути в однієї людини.

Тема є твердженням з однією стороною. `code_ids` — коди людей, які з ним погодилися б, `opposing_code_ids` — коди тих, хто сказав би протилежне. Функція `side` вирішує, на чиєму боці цитата. Без цього прихильники й противники однієї речі рахувалися б разом як «за».

## Сутності

- `themes` (`ThemeRow`): `id`, `project_id`, `key`, `name`, `claim`, `description`, `code_ids`, `counter_fragment_ids`, `counter_note`, `unknowns`, `nmf_topic`, `nmf_overlap`, `nmf_words`, `nmf_threshold`.
- `insights` (`InsightsRow`): `id`, `project_id`, `data` (JSON).
- `saturation` (`SaturationRow`): `id`, `project_id`, `data` (JSON).
- `topic_models` (`TopicModelRow`): `id`, `project_id`, `topics` (JSON).

## Публічний API (`api.py`)

- `build_themes(s, project_id, run_id=None) -> int` (разом з NMF і кривою насичення)
- `cross_check(s, project_id)`, `saturation(s, project_id) -> dict`
- `build_insights(s, project_id, run_id=None) -> dict`
- `insights(s, project_id) -> dict` (додає карти цінностей і матрицю «респондент × тема»)
- `themes(s, project_id) -> dict`, `theme_rows(s, project_id)`, `saturation_data(s, project_id)`
- `nmf_supported(theme_row) -> bool`

## Події

Не публікує і не слухає.

## Залежності

`coding`, `ingestion`, `llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
build_themes(s, pid)
themes(s, pid)["themes"][0]["nmf"]["supported"]
build_insights(s, pid)
insights(s, pid)["segments"]
```
