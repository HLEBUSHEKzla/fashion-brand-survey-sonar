# survey_plan

## Призначення

План опитування й етап 0. Код перевіряє покриття цілей (щонайменше 2 питання на ціль), глибину і план вибірки (щонайменше 9 інтерв'ю). Модель шукає дефекти формулювань за QAS-99. Знахідка моделі приймається, лише якщо її цитата дослівно є в тексті питання. Людина приймає або відхиляє зауваження, відхилене лишається відхиленим після повторного аудиту. Кожне збереження плану створює версію, стару можна відновити.

Відповіді на питання з дефектами `ASSUMPTION_LEADING` і `ASSUMPTION_PRESUPPOSITION` (якщо зауваження не відхилено) не рахуються в рівні сигналів.

Експерти оцінюють релевантність від 1 до 4. I-CVI рахується від 3 експертів.

## Сутності

- `survey_plans` (`SurveyPlanRow`): `id`, `project_id`, `plan` (JSON), `updated_at`.
- `audit_findings` (`AuditFindingRow`): `id`, `project_id`, `kind`, `severity`, `question_id`, `goal_id`, `problem_code`, `problem`, `quote`, `suggestion`, `source` (code, model), `status` (open, accepted, rejected), `resolution`.
- `plan_versions` (`PlanVersionRow`): `id`, `project_id`, `version`, `plan`, `author`, `note`, `created_at`.
- `cvi_ratings` (`CviRatingRow`): `id`, `project_id`, `expert`, `question_id`, `rating`.

## Публічний API (`api.py`)

- `save_plan(s, project_id, plan, author="", note="")`, `get_plan`, `question_index(plan)`
- `run_audit(s, project_id, run_id=None) -> int`, `resolve_finding`, `audit`, `biased_questions`
- `add_cvi(s, project_id, expert, ratings)`, `cvi`
- `draft_plan` (стартова анкета з рішень кроку 1), `checks`, `add_plan_check`, `set_importance` (важливість і яка відповідь доведе помилку), `propose_hypothesis`
- `set_question_version`: друге формулювання запитання для половини людей
- `is_style`, `is_reaction`, `BOUGHT`: запитання про стиль, про ставлення до ідеї й про останню покупку
- `plan_versions`, `plan_version`, `restore_version`

## Події

Слухає `HypothesisProposed`: тему зустрічі завершили кнопкою «Перевіримо».

## Залежності

`llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
run_audit(s, pid)
audit(s, pid)["findings"]
```
