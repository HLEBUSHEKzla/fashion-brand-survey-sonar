# API Сонара

Базова адреса локально: `http://127.0.0.1:8000`. Інтерактивна документація: `/docs` (Swagger) і `/redoc`.
Без авторизації працюють `/api/auth/login`, `/api/auth/refresh`, `/api/methods` і `/health`. Решта вимагає заголовок `Authorization: Bearer <access_token>`.
Доступ до проєкту перевіряється за `project_id` і роллю (`viewer` < `analyst` < `owner`). У таблицях колонка «Роль» показує мінімальну.

## Коди помилок

| Код | Коли |
| --- | --- |
| 401 | немає або прострочений токен, неправильний email чи пароль |
| 402 | вичерпано бюджет на модель |
| 403 | немає потрібної ролі в проєкті |
| 404 | об'єкт не знайдено |
| 409 | дію ще не можна виконати (немає даних, плану чи анкети) |
| 413 | файл більший за 10 МБ (`/files`, `/knowledge/files`) |
| 422 | неправильні дані запиту |
| 429 | забагато запитів, заголовок `Retry-After: 60` |
| 502 | модель не відповіла як слід або недоступна |

Обмеження частоти (POST, на адресу за хвилину): вхід 10, платні дії разом 30 (`chat`, `research`, `pipeline/run`, `audit/run`, `pilot`, `assess`, `analyze`, `check`).

## Авторизація

| Метод | Шлях | Що робить |
| --- | --- | --- |
| POST | `/api/auth/login` | form-data `username`, `password` → `{access_token, refresh_token, token_type}` |
| POST | `/api/auth/refresh` | `{refresh_token}` → нова пара токенів |
| GET | `/api/auth/me` | поточний користувач |
| POST | `/api/auth/password` | `{old_password, new_password}` (новий від 10 символів) |

## Проєкти й учасники

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/api/projects` | будь-хто | проєкти користувача з його роллю |
| POST | `/api/projects` | будь-хто | створити проєкт `{name, description}`, автор стає власником |
| GET | `/api/projects/{project_id}` | viewer | проєкт, ДНК бренду, цілі |
| PATCH | `/api/projects/{project_id}` | analyst | `{name, description}` |
| PUT | `/api/projects/{project_id}/brand` | analyst | `{brand_dna, research_goals}` |
| DELETE | `/api/projects/{project_id}?confirm=<назва>` | owner | видалити проєкт з даними (журнал вартості лишається) |
| GET | `/api/projects/{project_id}/members` | viewer | учасники |
| POST | `/api/projects/{project_id}/members` | owner | `{email, name, role, password}`; пароль потрібен новому користувачу |
| PATCH | `/api/projects/{project_id}/members/{user_id}` | owner | `{role}` |
| DELETE | `/api/projects/{project_id}/members/{user_id}` | owner | прибрати учасника |
| POST | `/api/projects/{project_id}/demo` | analyst | завантажити демонстраційний набір з `demo_data/` |

## Конвеєр і рішення людини

Шляхи далі починаються з `/api/projects/{project_id}`.

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/pipeline` | viewer | статус, етапи, точка очікування |
| GET | `/pipeline/estimate` | viewer | груба вилка вартості прогону і залишок бюджету |
| POST | `/pipeline/run` | analyst | запустити або продовжити до наступної точки рішення (у фоні) |
| POST | `/pipeline/reset` | analyst | `{stage}`: скинути етап і всі наступні |
| POST | `/decisions` | analyst | `{gate, choice, reason, own_opinion}` |
| GET | `/decisions` | viewer | журнал рішень |
| PATCH | `/decisions/{decision_id}/outcome` | analyst | `{outcome}`: що показала перевірка |

Етапи: `audit`, `ingest`, `codebook`, `coding`, `reliability`, `themes`, `insights`, `skeptic`, `alternatives`, `wave2`.
Точки рішення: `data` (approve, stop), `codebook` (approve, rebuild), `signals` (approve, stop), `alternative` (A, B, C, all).

## Етап 0: план і аудит

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/plan` | viewer | план |
| PUT | `/plan` | analyst | замінити план (JSON, у кожного питання `id` і `text`) |
| GET | `/plan/audit` | viewer | знахідки, CVI, покриття цілей |
| POST | `/plan/audit/run` | analyst | запустити аудит |
| PATCH | `/plan/audit/{finding_id}` | analyst | `{status, reason, new_text}`: open, accepted, rejected |
| POST | `/plan/cvi` | analyst | `{expert, ratings: {question_id: 1..4}}` |
| GET | `/plan/versions` | viewer | список версій |
| GET | `/plan/versions/{version}` | viewer | план версії |
| POST | `/plan/versions/{version}/restore` | analyst | відновити версію |

## Дані

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| POST | `/files` | analyst | multipart: csv форм, txt/md/docx інтерв'ю, srt/vtt/json розшифровки |
| POST | `/sheets` | analyst | імпорт з Google Таблиці `{url}` |
| GET | `/respondents` | viewer | респонденти |
| PATCH | `/respondents/{respondent_id}` | analyst | `{transcript_verified, speaker_roles}` |
| DELETE | `/respondents/{respondent_id}` | analyst | видалити респондента з фрагментами й кодуваннями |
| GET | `/fragments?q=&source_type=&respondent=` | viewer | репліки респондентів, до 500 |
| PATCH | `/fragments/{fragment_id}` | analyst | `{text, speaker_role}` |
| GET | `/data-quality` | viewer | прапорці анкет і застереження про вибірку |

## Кодування

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/codebook` | viewer | поточна версія кодбука з надійністю |
| POST | `/codebook/codes` | analyst | додати код `{name, definition, include, exclude, example}` |
| PUT | `/codebook/codes/{code_id}` | analyst | правка коду |
| DELETE | `/codebook/codes/{code_id}` | analyst | видалити код і його кодування |
| GET | `/codings` | viewer | кодування, нотатки, статистика цитат |
| POST | `/codings` | analyst | `{fragment, code_id, quote, stance}`: ручне кодування |
| PATCH | `/codings/{coding_id}` | analyst | `{review}`: accepted, rejected або порожньо |
| GET | `/gold` | viewer | золотий набір і каппа модель проти людини |
| PUT | `/gold/{fragment}` | analyst | `{code_ids}` |

## Аналіз і сигнали

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/themes` | viewer | теми, цитати «за» і «проти», перевірка NMF |
| GET | `/saturation` | viewer | крива нових кодів |
| GET | `/insights` | viewer | сегменти, драбини, карти цінностей, матриця «респондент × тема» |
| GET | `/closed-answers` | viewer | розподіли закритих питань з інтервалами, відсіяні анкети, ціна за Van Westendorp |
| GET | `/closed-answers/contrasts?by=Q2` | viewer | чим група відрізняється від решти: частки, p, q; без `by` розріз береться з критеріїв гіпотез |
| GET | `/signals` | viewer | сигнали з рівнем, довірою, вердиктом скептика і гіпотези команди |
| PATCH | `/signals/{signal_id}/review` | analyst | `{status, note, title, claim}`: accepted, changed, rejected |
| POST | `/signals/{signal_id}/behavior` | analyst | `{kind, description, n, passed}`; kind: preorder, clicks, waitlist, sales |

## Альтернативи і друга хвиля

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/alternatives` | viewer | три альтернативи з контраргументами й цитатами |
| PUT | `/alternatives/{key}/business` | analyst | `{price, unit_cost, conversion_pct, ads_pct, ops_pct, batch}` |
| GET | `/wave2` | viewer | анкета і результати |
| PUT | `/wave2/questionnaire` | analyst | правка анкети (скидає результати) |
| GET | `/wave2/questionnaire.md` | viewer | анкета текстом |
| PUT | `/wave2/target` | analyst | `{target}`: цільовий профіль семантичного диференціала, від −3 до 3 |
| POST | `/wave2/pilot` | analyst | перевірка зрозумілості синтетичними персонами |
| POST | `/wave2/results` | analyst | CSV результатів → розрахунок |
| GET | `/wave2/demo-results.csv` | viewer | синтетичні відповіді файлом |
| POST | `/wave2/demo-results` | analyst | порахувати на синтетичних відповідях |

## Чат, база знань, ідеї, конкуренти, інтернет

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| POST | `/chat` | viewer | `{question}` → відповідь з цитатами |
| GET | `/chat` | viewer | власна історія чату |
| GET | `/knowledge` | viewer | документи бази знань |
| POST | `/knowledge` | analyst | `{title, text, kind}`; kind: internal, external, expert, sales |
| POST | `/knowledge/files` | analyst | multipart `file`, `kind`: pdf, docx, xlsx, md, txt, csv |
| POST | `/knowledge/{doc_id}/check` | analyst | перевірка тверджень проти даних |
| DELETE | `/knowledge/{doc_id}` | analyst | видалити документ |
| GET | `/ideas` | viewer | банк ідей |
| POST | `/ideas` | analyst | `{title, description}` |
| POST | `/ideas/{idea_id}/assess` | analyst | оцінка проти сигналів |
| PATCH | `/ideas/{idea_id}` | analyst | `{title, description, status, test_threshold, test_result}` |
| DELETE | `/ideas/{idea_id}` | analyst | видалити ідею |
| GET | `/competitors` | viewer | конкуренти |
| GET | `/competitors/map` | viewer | карта позиціонування |
| POST | `/competitors` | analyst | `{name, tier, url, notes}`; tier: mass, mid, niche, premium, luxury |
| POST | `/competitors/{competitor_id}/analyze?web=false` | analyst | профіль конкурента, `web=true` додає пошук |
| PATCH | `/competitors/{competitor_id}` | analyst | правка |
| DELETE | `/competitors/{competitor_id}` | analyst | видалити |
| POST | `/research` | analyst | `{query}` → пошук в інтернеті |
| GET | `/research` | viewer | збережені пошуки |

## Звіт, методики, бюджет

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/report.md` | звіт у Markdown (viewer) |
| GET | `/api/projects/{project_id}/export/{table}.csv` | таблиці `signals`, `kano`, `decisions`, `codings`, `alternatives` (viewer) |
| GET | `/api/methods` | реєстр методик з версією |
| GET | `/api/llm/budget` | витрачено по всіх проєктах, ліміти, розбивка за задачами |
| GET | `/api/llm/calls` | останні 100 викликів у проєктах користувача |
| GET | `/health` | перевірка стану |
