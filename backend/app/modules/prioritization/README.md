# prioritization

## Призначення

Сигнали з рівнями доказовості. Рівень (гіпотеза, сигнал, підтверджено, перевірено поведінкою) виставляє код, правила описані в [methods](../methods/README.md).

Порядок роботи:

1. `find_refutations`: друга модель перечитує весь корпус лише в пошуку протилежного досвіду. Цитати перевіряються кодом.
2. `build_signals`: докази з кодування, протидокази з кодування, тем і пошуку спростувань. Дублікати анкет рахуються як одна людина. Відповіді на навідні питання й питання з припущенням не йдуть у рівень. Якщо рівень вищий за гіпотезу, а обидва кодувальники зійшлися на меншій кількості людей, ніж поріг шуму (не менше 3), і людина не підтвердила коди трьох респондентів, рівень знижується до гіпотези. Тут же рахуються інтервал Вілсона, стійкість топу і довіра за мотивами CERQual.
3. `enrich_signals`: JTBD, попередній Кано, відповідність ДНК, реакції, пріоритет. ДНК бренду з'являється лише на цьому кроці.
4. `compare_hypotheses`: гіпотези команди порівнюються з уже зафіксованими сигналами. Код не дає статус «підтримано» без сигналу рівня 2 і вище.
5. `check_hypotheses` (`closed.py`): якщо команда записала числовий критерій, модель перекладає його у формулу, бачачи лише текст гіпотези й питання, але не відповіді. Частки, інтервали й вердикт рахує код. Критерій важить більше за враження від розповідей, розбіжність пишеться в пояснення. Група до 5 відповідей вердикту не дає.

Стійкість топу: `k = min(5, max(1, тем // 2))`, сигнал із топу, який лишається в ньому менш ніж у 80% бутстреп-вибірок, позначається `top_k_fragile` (проєктне рішення).

Пріоритет: `100 × нижня межа частки × рівень/4 × (1 − частка протидоказів)`. Це порядок показу, а не методика.

Стеля рівня залежить від виду твердження. «Куплю» без вчинків не вище «сигналу». Причину («беру через тканину») підтверджує лише перевірка, де змінили одну деталь.

Після побудови рівень змінюють: скептик (тільки вниз), друга хвиля (на один щабель вниз або з 2 на 3), поведінковий тест (до 4 або вниз до гіпотези).

## Сутності

- `signals` (`SignalRow`): `id`, `project_id`, `key`, `theme_key`, `title`, `claim`, `level`, `level_label`, `reasons`, `n_respondents`, `source_types`, `counter_share`, `evidence`, `counter_evidence`, `fragility`, `top_k_fragile`, `nmf_supported`, `skeptic`, `unknowns`, `extra` (частка з інтервалом, перевірка спростувань, чутливість, довіра, пріоритет, JTBD, Кано, ДНК, друга хвиля, стеля рівня, розрив між словами й учинками), `claim_kind`, `review`.
- `behavior_tests`: перевірка вчинком — сходинка, поріг до початку, скільки бачили, скільки зробили.
- `audience_choices`: кола людей (назва й ознаки), причина, які анкети на той час уже були, хто описав. Попередні описи не стираються.
- `founder_wishes`, `vision_points`, `point_clashes`: наскільки що важливо кожному засновникові; що вони додали від себе; що чому заважає.
- `hypothesis_checks` (`HypothesisCheckRow`): `id`, `project_id`, `hypothesis_id`, `text`, `status` (supported, contradicted, not_enough), `signal_keys`, `explanation`, `numbers` (перевірені умови критерію).

## Публічний API (`api.py`)

- `find_refutations(s, project_id, run_id=None) -> dict`
- `build_signals(s, project_id, refutations=None) -> int`
- `apply_skeptic(s, signal_id, verdict)`, `enrich_signals`, `compare_hypotheses`
- `closed_summary(s, project_id)`, `closed_digest`: розподіли закритих питань без неуважних і повторних анкет
- `apply_wave2(s, project_id, findings)`, `review_signal`, `set_kind`, `resettle`
- `links`: зв'язки між відповідями, насамперед зі стилем одягу. Це привід придивитися, а не висновок: рахується поправка на багато порівнянь
- `ours`, `choose`, `circles_of`: кола людей, зачіпки у відповідях, кого ще не чули. «Ще не знаємо» — теж відповідь
- `own_and_strangers`, `then_and_now`: свої поруч із незнайомими, минуле опитування поруч із новим
- `sides`, `set_wish`, `add_vision`, `add_clash`: бажання засновників і слова людей двома сторонами, без зведення й порад
- `answer_checks`: сім перевірок, чи можна спиратися на слова
- `behavior_tests`, `add_behavior_test`, `finish_behavior_test`, `drop_behavior_test`
- `assumption_queue`, `named_sizes`
- `signal_rows(s, project_id, min_level=1, include_rejected=False)`, `signals(s, project_id)`, `quotes_of(rows, keys, per_signal=3)`

## Події

Слухає `AudienceChanged` і `ExternalEvidenceChecked` (переглядає рівні). Публікує `ClaimReworded`, коли висновок сформулювали інакше. Відповідає на `JourneyFacts`, `JourneyTexts` і `JourneyEvidence`. Питає `SalesNeeded` і `OwnCorrection`.

## Залежності

`analysis`, `coding`, `ingestion`, `survey_plan`, `projects`, `llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
build_signals(s, pid, find_refutations(s, pid))
for sig in signal_rows(s, pid, min_level=2):
    print(sig.key, sig.level_label)
```
