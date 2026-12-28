# coding

## Призначення

Кодбук, кодування і надійність. Модель складає чернетку кодбука на випадковій вибірці фрагментів (близько 60 тис. символів), людина затверджує його, потім усі фрагменти кодуються пачками з кодбуком у кеші. Кожна цитата перевіряється кодом на дослівність. Вигадана цитата зберігається з `verbatim=False` і в докази не йде.

Думки, для яких коду не знайшлося, кодувальник записує в нотатки. Кожного разу іншими словами, тому `widen_codebook` зводить схожі записи в один код (його мають підтримати щонайменше 3 різні людини, рахує код) і переглядає за новими кодами весь корпус. Такі коди мають `origin = found` і потрапляють у нову версію кодбука без окремої зупинки: людина бачить їх на екрані й може видалити.

Приклад у кодбуку має бути дослівною цитатою респондента. Якщо модель переказала своїми словами, приклад прибирається (`link_examples`).

Другий кодувальник на іншій моделі (`ModelRole.SKEPTIC`) незалежно кодує всі фрагменти. Для кожного коду рахується каппа, для всіх разом альфа Кріппендорфа. Обидві моделі від одного виробника і можуть помилятися однаково, тому висока згода не замінює золотого набору людини. Код, який поставили обидва, має `confidence` 1, лише перший 0,5. Знайдене тільки другим іде людині в нотатки. Потім спірні коди (0,5) перевіряє за визначенням основна модель (`self_check`). Відхилені отримують `confidence` 0 і в докази не йдуть, поки людина їх не прийме.

Золотий набір: людина кодує до 50 випадкових фрагментів, не бачачи кодів моделі. Каппа рахується від 10 закодованих фрагментів і лише для кодів, які людина поставила щонайменше 10 разів. Ціль 0,6.

## Сутності

- `codebooks` (`CodebookRow`): `id`, `project_id`, `version`, `status` (draft, approved), `codes` (JSON: `id`, `name`, `definition`, `include`, `exclude`, `example`, `origin`), `prompt_version`, `created_at`.
- `code_assignments` (`CodeAssignmentRow`): `id`, `project_id`, `fragment_id`, `fragment_code`, `respondent`, `source_type`, `code_id`, `quote`, `verbatim`, `verified_source`, `stance` (for, against), `coder` (main, human), `review` (accepted, rejected), `confidence`.
- `gold_codings` (`GoldCodingRow`): `id`, `project_id`, `fragment_code`, `code_ids`, `user_name`.
- `coding_notes` (`CodingNoteRow`): `id`, `project_id`, `fragment_code`, `kind` (ambiguous, new_code, rejected_quote, merged_code, second_coder, self_check), `note`.
- `reliability_runs` (`ReliabilityRunRow`): `id`, `project_id`, `n_fragments`, `alpha`, `per_code`, `created_at`.

## Публічний API (`api.py`)

- `build_codebook(s, project_id, run_id=None)`, `approve_codebook`, `current_codebook`, `codebook_xml(codebook_row)`, `codebook`
- `add_code`, `edit_code`, `delete_code`
- `code_all(s, project_id, run_id=None)` (кодування людини переживає повторний прогін)
- `widen_codebook(s, project_id, run_id=None)`
- `reliability(s, project_id, run_id=None)` (разом із самоперевіркою)
- `add_coding` (цитата має бути дослівною), `review_coding`
- `codings`, `assignments(s, project_id, only_verbatim=True)`, `code_respondent_counts`, `new_code_notes`
- `save_gold`, `gold`

`assignments` за замовчуванням віддає лише дослівні, не відхилені людиною і не зняті самоперевіркою коди.

## Події

Слухає `FragmentChanged` (перевіряє цитати ще раз) і `RespondentDeleted` (видаляє кодування людини-респондента).

## Залежності

`ingestion`, `llm`, `methods`, `identity` (HTTP), `shared`.

## Приклад

```python
build_codebook(s, pid)
approve_codebook(s, pid)
code_all(s, pid)
reliability(s, pid)["weak_codes"]
```
