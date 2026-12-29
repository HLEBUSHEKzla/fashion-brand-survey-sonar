# ingestion

## Призначення

Прийом даних: CSV форм, письмові інтерв'ю txt, md, docx, готові розшифровки srt, vtt, json. Ролі дикторів визначаються автоматично (за міткою або за тим, хто частіше питає) і правляться людиною. Перед збереженням текст знеособлюється. Анкети з віком «до 18» не зберігаються, у відповіді імпорту є їх кількість (`minors_skipped`). Повторний імпорт того самого респондента замінює його дані.

Перевірка якості позначає провалене питання на уважність, дублікати (спільні трійки слів, поріг 0,5, тексти від 20 слів), короткі відповіді, однакові шкали підряд і суперечливі ціни. Повний дублікат у доказах рахується як та сама людина. Пороги є проєктними рішеннями.

## Сутності

- `respondents` (`RespondentRow`): `id`, `project_id`, `code` (F01, I03, T02), `source_type` (form, interview, transcript), `source_file`, `wave`, `service`, `speaker_roles`, `transcript_verified`, `answers`, `audience` (own — знайомі, strangers — чужі, порожнє — невідомо), `import_id`, `created_at`.
- `imports`: файл, звідки взяті люди, скільки прочитано.
- `fragments` (`FragmentRow`): `id`, `project_id`, `respondent_id`, `code`, `source_type`, `question_id`, `speaker_label`, `speaker_role`, `context` (питання інтерв'юера), `text`, `start`, `end`, `low_confidence`, `order`.

## Публічний API (`api.py`)

- `import_file(s, project_id, filename, data, plan_questions) -> dict`
- `update_respondent(s, project_id, respondent_id, transcript_verified, speaker_roles)`
- `edit_fragment(s, project_id, fragment_id, text, speaker_role)` (новий текст знову знеособлюється)
- `delete_respondent(s, project_id, respondent_id)`
- `fragments(s, project_id, q=None, source_type=None, respondent=None, only_respondent=True, limit=2000)`
- `respondents`, `fragment_index`, `corpus_documents(frags)`
- `set_audience(s, project_id, ids, audience)`, `groups`: свої й чужі рахуються окремо
- `duplicates(s, project_id)`, `data_quality(s, project_id, questions)`
- `Anonymizer`

## Події

Публікує `AudienceChanged` (слухає `prioritization`). Відповідає на `JourneyFacts`. Ще публікує `FragmentsCreated` (підписників немає), `FragmentChanged` і `RespondentDeleted` (слухає `coding`).

## Залежності

`shared`. HTTP-рівень також бере `integrations` (Google Таблиці), `survey_plan` (питання плану) і `identity`.

## Приклад

```python
stats = import_file(s, pid, "T02.vtt", data, question_index(plan))
```
