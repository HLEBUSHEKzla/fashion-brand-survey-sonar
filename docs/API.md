# API Сонара

Базова адреса локально: `http://127.0.0.1:8000`. Інтерактивна документація: `/docs` (Swagger) і `/redoc`.
Усі ендпоінти, крім `/api/auth/login`, `/api/auth/refresh` і `/health`, вимагають заголовок `Authorization: Bearer <access_token>`.
Доступ до проєкту перевіряється за `project_id` і роллю (`viewer` < `analyst` < `owner`).

## Авторизація

| Метод | Шлях | Що робить |
| --- | --- | --- |
| POST | `/api/auth/login` | form-data `username`, `password` → `{access_token, refresh_token}` |
| POST | `/api/auth/refresh` | `{refresh_token}` → нова пара токенів |
| GET | `/api/auth/me` | поточний користувач |

## Проєкти

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects` | проєкти користувача з його роллю |
| POST | `/api/projects` | створити проєкт `{name, description}` |
| GET | `/api/projects/{project_id}` | проєкт, ДНК бренду, цілі |
| PUT | `/api/projects/{project_id}/brand` | `{brand_dna, research_goals}` |
| POST | `/api/projects/{project_id}/demo` | завантажити демонстраційний набір з `demo_data/` |

## Конвеєр і рішення людини

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/pipeline` | стан конвеєра: етапи, статуси, точка очікування рішення |
| POST | `/api/projects/{project_id}/pipeline/run` | запустити або продовжити до наступної точки рішення (у фоні) |
| POST | `/api/projects/{project_id}/decisions` | рішення людини `{gate, choice, reason}` |
| GET | `/api/projects/{project_id}/decisions` | журнал рішень |

Етапи: `audit` → `ingest` → `codebook` → [рішення: затвердити кодбук] → `coding` → `themes` → `signals` → `skeptic` → [рішення: прийняти сигнали] → `alternatives` → [рішення: обрати альтернативу] → `wave2`.

## Етап 0: план і аудит

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/plan` | цілі, питання, план вибірки |
| PUT | `/api/projects/{project_id}/plan` | замінити план (JSON) |
| GET | `/api/projects/{project_id}/plan/audit` | знахідки аудиту (покриття, QAS-99, глибина, вибірка) і CVI |
| POST | `/api/projects/{project_id}/plan/cvi` | оцінка експерта `{expert, ratings: {question_id: 1..4}}` |

## Дані

| Метод | Шлях | Що робить |
| --- | --- | --- |
| POST | `/api/projects/{project_id}/files` | multipart-файл: csv форм, txt/docx інтерв'ю, srt/vtt/json розшифровки |
| POST | `/api/projects/{project_id}/sheets` | імпорт з Google Таблиці `{url}` (посилання з доступом на перегляд) |
| GET | `/api/projects/{project_id}/respondents` | респонденти з типом джерела, кількістю фрагментів, позначкою «звірено з аудіо» |
| PATCH | `/api/projects/{project_id}/respondents/{respondent_id}` | `{transcript_verified, speaker_roles: {"Speaker 1": "interviewer"}}` |
| GET | `/api/projects/{project_id}/fragments?q=&source_type=&respondent=` | знеособлені фрагменти, повнотекстовий пошук |

## Кодування

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/codebook` | поточна версія кодбука з кодами і статусом |
| PUT | `/api/projects/{project_id}/codebook/codes/{code_id}` | правка коду людиною |
| GET | `/api/projects/{project_id}/codings` | призначені коди з цитатами і результатом перевірки цитат |

## Аналіз і сигнали

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/themes` | теми, докази, протидокази, підтримка тематичною моделлю |
| GET | `/api/projects/{project_id}/saturation` | крива насичення за Guest 2020 |
| GET | `/api/projects/{project_id}/signals` | сигнали з рівнем доказовості, причинами, стійкістю і вердиктом скептика |

## Альтернативи і друга хвиля

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/alternatives` | три альтернативи позиціонування з контраргументами |
| GET | `/api/projects/{project_id}/wave2` | анкета другої хвилі (Кано, MaxDiff, Van Westendorp) |
| POST | `/api/projects/{project_id}/wave2/results` | CSV результатів другої хвилі → розрахунок Кано, MaxDiff, цін |

## Чат, база знань, ідеї, конкуренти, інтернет

| Метод | Шлях | Що робить |
| --- | --- | --- |
| POST | `/api/projects/{project_id}/chat` | `{question}` → відповідь з посиланнями на фрагменти |
| GET | `/api/projects/{project_id}/chat` | історія чату |
| GET/POST | `/api/projects/{project_id}/knowledge` | документи бази знань `{title, text}` |
| POST | `/api/projects/{project_id}/knowledge/{doc_id}/check` | перевірка тверджень документа проти даних |
| GET/POST | `/api/projects/{project_id}/ideas` | банк ідей `{title, description}` |
| POST | `/api/projects/{project_id}/ideas/{idea_id}/assess` | оцінка ідеї на основі сигналів |
| GET/POST | `/api/projects/{project_id}/competitors` | конкуренти `{name, tier, url, notes}`; tier: mass, niche, premium, luxury |
| POST | `/api/projects/{project_id}/competitors/{competitor_id}/analyze` | профіль конкурента з урахуванням рівня ринку |
| POST | `/api/projects/{project_id}/research` | `{query}` → пошук в інтернеті з оцінкою надійності джерел |
| GET | `/api/projects/{project_id}/research` | збережені зовнішні джерела |

## Звіт і бюджет

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/report.md` | звіт у Markdown |
| GET | `/api/llm/budget` | витрачено, ліміт, розбивка за задачами |
| GET | `/api/llm/calls` | журнал викликів моделі |
| GET | `/health` | перевірка стану |
