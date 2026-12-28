# strategy

## Призначення

Скептик і альтернативи позиціонування.

Скептик працює на іншій моделі за факторизованим Chain-of-Verification у три кроки: складає питання до висновків; відповідає на них, бачачи лише цитати і питання, без висновку; бачить висновок, докази й відповіді та виносить вердикт `holds`, `weakens` або `fails`. Міркувань аналітика він не бачить. Перевіряються до 12 верхніх сигналів. Вердикт може лише знизити рівень: `fails` до гіпотези, `weakens` знімає «підтверджено».

Стратег будує три альтернативи, скептик дає до них контраргументи. У `signal_keys` лишаються тільки сигнали рівня 2 і вище, решта переходить у `hypotheses_used`. Бізнес-картка рахується з чисел, які вводить команда: маржа, прибуток на 1000 відвідувачів, вартість і окупність партії.

## Сутності

- `alternatives` (`AlternativeRow`): `id`, `project_id`, `key` (A, B, C), `title`, `segment`, `needs`, `aesthetic`, `gives_up`, `signal_keys`, `hypotheses_used`, `risks`, `to_validate`, `counter_arguments`, `business_card`.

## Публічний API (`api.py`)

- `run_skeptic(s, project_id, run_id=None)`
- `build_alternatives(s, project_id, run_id=None, competitors=None)`
- `alternatives(s, project_id)`
- `save_business(s, project_id, key, data)`

## Події

Не публікує і не слухає.

## Залежності

`prioritization`, `projects`, `llm`, `identity` (HTTP), `shared`.

## Приклад

```python
run_skeptic(s, pid)
build_alternatives(s, pid)
```
