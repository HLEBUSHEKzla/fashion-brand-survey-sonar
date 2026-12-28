# Звірка MVP з ТЗ і план виправлень

Звірка з [TZ.md](TZ.md) від 28.12.2026: код бекенду, маршрути API і кожен екран. Мета — щоб дослідження можна було провести від порожнього проєкту до звіту вручну, через інтерфейс.

## Знайдені помилки

| № | Що не так | Виправлення |
| --- | --- | --- |
| П1 | Роздача фронтенду віддавала файли поза `frontend/dist`: запит із `..%2f` діставав `.env` | Перевірка шляху `safe_static`, тест `test_static.py` |
| П2 | Після нової збірки відкрита вкладка просить старі файли і показує порожній екран | `index.html` без кешу, у фронтенді перезавантаження при помилці завантаження модуля і зрозумілий екран помилки |
| П3 | Після перезапуску етапу старі рішення автоматично відкривали ворота | Рахуються лише рішення, новіші за завершення етапу |
| П4 | Ліміт на прогін рахувався за весь час життя проєкту | Окремий лічильник на кожен запуск після скидання |
| П5 | Рішення можна було надіслати, коли конвеєр на нього не чекає | 422 з поясненням |
| П6 | «Думка команди» з форми рішення губилася | Поле `own_opinion` у журналі |
| П7 | Журнал викликів моделі показував виклики чужих проєктів | Фільтр за членством |
| П8 | Відповіді на закриті питання не впливали на гіпотези: 27 з 35 питань форми система лише зберігала | Критерій перекладається у формулу наосліп, рахує код (`closed.py`) |
| П9 | Думка поза кодбуком розсипалася на записи різними словами й губилася | `widen_codebook`: щонайменше троє людей — новий код |
| П10 | Кодбук показував «0 людей» до кодування | «ще не пораховано», у прикладу є посилання на відповідь |
| П11 | Анкети неповнолітніх відкидалися мовчки, а питання про вік своїми словами не впізнавалося | Лічильник в імпорті, `is_minor` |
| П12 | Тема могла об'єднати протилежні думки: «дропи: азарт проти роздратування» мала 20 «за» і 0 «проти» | Тема — твердження з однією стороною, протилежні коди рахуються як «проти» |
| П13 | Критерій гіпотези перекладався без цілей дослідження: з п'яти «домашніх» візерунків узято три, і H2 вийшла спростованою | Цілі йдуть у запит, причина відсутнього вердикту названа точно |
| П14 | Оцінка ідей бачила лише сигнали й не помічала рідкісних прямих свідчень | Оцінка читає всі відповіді, цитати перевіряє код |
| П15 | Карта позиціонування ставила всіх в одну точку | Шкала приходить із сервера, підписи не накладаються |

## Чого бракує проти розділу «Входить у MVP»

| Розділ ТЗ | Бракує |
| --- | --- |
| Етап 0 | прийняти чи відхилити правку, повторний аудит окремо від конвеєра, матриця покриття, версії плану, редактор без JSON |
| Дані | виправити знеособлення, видалити респондента, вставити текст вручну |
| Кодбук | додати й видалити код, прийняти чи відхилити кодування, золотий набір з каппою «людина — модель» |
| Етап 4, прихований шар | драбини laddering і карта цінностей, розрив слів і дій, лідери-користувачі, профіль естетики |
| Етап 5 | сегменти, матриця «респондент × тема» |
| Етап 6 | пріоритет з формулою, попередня категорія Кано, фільтр ДНК, матриця «важливо × наше», 2–3 можливі реакції, перевірка людиною |
| Альтернативи | бізнес-картка |
| Друга хвиля | opportunity, семантичний диференціал, пілот на синтетичних персонах, правка анкети, вплив реальних результатів на рівень доказовості |
| Методики | реєстр в інтерфейсі |
| Налаштування | учасники й ролі, перейменування і видалення проєкту, зміна пароля, витрати |
| Ідеї, конкуренти, база знань | редагування, видалення, статус тесту ідеї, файли в базі знань, карта позиціонування |
| Експорт | PDF, таблиці CSV для Google Таблиць |
| Бекенд | обмеження частоти запитів, оцінка вартості перед прогоном, CI |

## Контракт API для виправлень

Усі шляхи без префікса починаються з `/api/projects/{id}`. Зміни доступні ролі «аналітик» і вище, якщо не сказано інше.

### Методики, проєкт, учасники

- `GET /api/methods` → `{version, methods: [{id, name, purpose, source_title, source_url, params, thresholds, verified, version, notes}]}`
- `PATCH /` `{name?, description?}`; `DELETE /?confirm=<точна назва>` (власник)
- `GET /members` → `[{user_id, email, name, role}]`; `POST /members` `{email, name?, role, password?}` (власник; пароль обов'язковий лише для нового користувача, від 10 символів); `PATCH /members/{user_id}` `{role}`; `DELETE /members/{user_id}`. Останнього власника прибрати не можна
- `POST /api/auth/password` `{old_password, new_password}`

### План

- `POST /plan/audit/run` → те саме, що `GET /plan/audit`
- `GET /plan/audit` доповнено: `findings[].status` (`open | accepted | rejected`), `findings[].resolution`, `coverage: [{goal_id, text, questions: []}]`, `orphan_questions: []`
- `PATCH /plan/audit/{finding_id}` `{status, reason?, new_text?}`; `new_text` замінює текст питання і створює нову версію плану
- `GET /plan/versions` → `[{version, author, created_at, note, questions}]`; `GET /plan/versions/{version}`; `POST /plan/versions/{version}/restore`

### Дані

- `PATCH /fragments/{fragment_id}` `{text?, speaker_role?}`; `DELETE /respondents/{respondent_id}`

### Кодбук і кодування

- `POST /codebook/codes` `{name, definition, include, exclude, example}`; `DELETE /codebook/codes/{code_id}`
- `GET /codings`: у `assignments[]` є `id`, `coder` (`main | human`), `review` (`"" | accepted | rejected`)
- `POST /codings` `{fragment, code_id, quote, stance}`; `PATCH /codings/{id}` `{review}`
- `GET /gold` → `{target, done, mean_kappa, goal, per_code: {code: {kappa, band, human, model}}, items: [{fragment, respondent, context, text, code_ids: null | []}]}`; `PUT /gold/{fragment}` `{code_ids: []}`. Коди моделі в `items` не показуються, щоб людина кодувала наосліп

### Глибинний шар

- `GET /insights` → `{segments: [{key, name, description, respondents, needs, pains, delights, price_note, language}], ladders: [{respondent, fragment, elements: [{text, level}]}], value_maps: {"1": [{source, target, direct, total}], ...}, say_do_gaps: [{respondent, says, says_fragment, does, does_fragment, note}], lead_users: [{respondent, fragment, quote, behaviour, idea}], aesthetics: [{left, right, position, respondents, quotes: [{fragment, quote}]}], matrix: {themes: [{key, name}], rows: [{respondent, segment, cells: {T1: 2}}]}, insufficient_evidence}`. `position` від −3 до 3, рівні драбини `A | C | V`

### Сигнали

- `GET /signals`: у сигналі є `priority` (0–100), `priority_formula`, `market_share` (0–1), `jtbd`, `kano_prelim`, `brand_fit: {verdict: core | compatible | conflict | unknown, reason}`, `quadrant` (`core | give_up | niche | drop | unknown`), `reactions: [{action, consequence}]`, `review: {status, note, by, at}`, `wave2`
- `PATCH /signals/{signal_id}/review` `{status: accepted | changed | rejected, note, title?, claim?}`

### Альтернативи і друга хвиля

- `PUT /alternatives/{key}/business` `{price, unit_cost, conversion_pct, ads_pct, ops_pct, batch}` → `business_card` з полями введення і `computed: {unit_margin, margin_pct, revenue_per_1000, profit_per_1000, batch_cost, break_even_units}`
- `PUT /wave2/questionnaire` — вся анкета після ручних правок; `PUT /wave2/target` `{target: {"0": 2, ...}}` — цільовий профіль бренду за парами
- `POST /wave2/pilot` → `questionnaire.pilot: {issues: [{persona, item_id, problem, suggestion}], note}`
- Анкета доповнена `needs: [{id, text, source_key}]` і `semantic: {pairs: [{left, right}], objects: [{key, title}], target}`; результати — `opportunity: [{id, text, importance, satisfaction, opportunity, ci}]`, `semantic: [{key, title, profile, distance}]`, `synthetic: bool`
- `GET /wave2/questionnaire.md` — текст для Google Forms

### Ідеї, конкуренти, база знань

- `PATCH /ideas/{id}` `{title?, description?, status?, test_threshold?, test_result?}`, статус `new | testing | confirmed | rejected`; `DELETE /ideas/{id}`
- `PATCH /competitors/{id}`, `DELETE /competitors/{id}`; новий рівень `mid`; `POST /competitors/{id}/analyze?web=true` спершу шукає факти в інтернеті; `GET /competitors/map` → `{axes: {x: [ліво, право], y: [низ, верх]}, points: [{name, tier, x, y, own}], note}`
- `POST /knowledge/files` (pdf, docx, md, txt, csv, xlsx), `DELETE /knowledge/{id}`, поле `kind` (`internal | external | expert | sales`)

### Рішення, прогін, експорт

- `POST /decisions` приймає `own_opinion`; `PATCH /decisions/{id}/outcome` `{outcome}` — що показала перевірка
- `GET /pipeline/estimate` → `{tokens, low_usd, high_usd, remaining_usd, note}`
- `GET /export/{table}.csv`, таблиці `signals | kano | decisions | codings | alternatives`
- `429` — забагато запитів

## Свідомі відступи від ТЗ у MVP

| У ТЗ | Зараз | Чому |
| --- | --- | --- |
| Міграції Alembic | `create_all` і список доданих колонок | Схема ще змінюється щодня |
| Message Batches | Паралельні виклики з кешем | Відповідь пакета може йти годину, на захисті потрібен живий прогін |
| SSE і потік у чаті | Опитування стану раз на кілька секунд | ТЗ дозволяє обидва варіанти для фонових задач |
| Чекпойнти в Postgres | Чекпойнти в SQLite, результати етапів у основній БД | Якщо файл зникне, граф пропустить уже виконані етапи |
| Експорт у Google Таблиці через OAuth | CSV, який відкривається в Таблицях | Потрібен окремий проєкт Google Cloud |
| MaxDiff з ієрархічним Байєсом, крива NMS | Бал за підрахунком, чотири точки Van Westendorp | Для вибірки до 150 людей різниця мала |
| pgvector, ембедінги | Не підключені | ТЗ відкладає їх, доки корпус менший за 200 тис. токенів |
