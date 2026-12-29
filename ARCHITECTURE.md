# Архітектура Сонара

Сонар — модульний моноліт: один застосунок FastAPI і один деплой, усередині 23 модулі. Обґрунтування лежить у [docs/TZ.md](docs/TZ.md), розділ «Модульна архітектура», а для шляху бренду в [docs/TZ_BRAND.md](docs/TZ_BRAND.md), розділ 10. Тут коротка карта того, що є в коді.

## Карта модулів

| Модуль | Що робить | Таблиці |
| --- | --- | --- |
| [`identity`](backend/app/modules/identity/README.md) | вхід, JWT, ролі, учасники проєкту | users, memberships |
| [`projects`](backend/app/modules/projects/README.md) | проєкт, ДНК бренду, цілі | projects, waves |
| [`methods`](backend/app/modules/methods/README.md) | реєстр методик і калькулятори | немає |
| [`llm`](backend/app/modules/llm/README.md) | шлюз до Claude: бюджет, кеш, схеми, журнал вартості | llm_calls |
| [`survey_plan`](backend/app/modules/survey_plan/README.md) | план опитування, етап 0, CVI, версії плану | survey_plans, plan_versions, audit_findings, cvi_ratings |
| [`ingestion`](backend/app/modules/ingestion/README.md) | форми, інтерв'ю, розшифровки, знеособлення, якість даних | respondents, imports, fragments |
| [`integrations`](backend/app/modules/integrations/README.md) | Google Таблиці | немає |
| [`coding`](backend/app/modules/coding/README.md) | кодбук, кодування, перевірка цитат, надійність, золотий набір | codebooks, code_assignments, gold_codings, coding_notes, reliability_runs |
| [`analysis`](backend/app/modules/analysis/README.md) | теми, NMF, крива насичення, глибинний шар | themes, insights, topic_models, saturation |
| [`prioritization`](backend/app/modules/prioritization/README.md) | пошук спростувань, сигнали, рівні, гіпотези команди, перевірка слів ділом, зв'язки між відповідями, кола людей, бажання засновників поруч зі словами людей | signals, hypothesis_checks, behavior_tests, audience_choices, founder_wishes, vision_points, point_clashes |
| [`strategy`](backend/app/modules/strategy/README.md) | скептик, альтернативи, бізнес-картка | alternatives |
| [`quant`](backend/app/modules/quant/README.md) | друга хвиля | wave2 |
| [`search`](backend/app/modules/search/README.md) | чат з корпусом | chat_messages |
| [`knowledge`](backend/app/modules/knowledge/README.md) | база знань і перевірка тверджень | kb_documents |
| [`ideas`](backend/app/modules/ideas/README.md) | банк ідей | ideas |
| [`competitors`](backend/app/modules/competitors/README.md) | конкуренти за рівнями ринку | competitors |
| [`research`](backend/app/modules/research/README.md) | пошук в інтернеті, звірка висновків з науковими працями | search_runs, external_evidence |
| [`orchestration`](backend/app/modules/orchestration/README.md) | конвеєр, точки рішення, журнал рішень, демо-набір | pipeline_runs, human_decisions |
| [`reporting`](backend/app/modules/reporting/README.md) | звіт у Markdown і таблиці CSV | немає |
| [`journey`](backend/app/modules/journey/README.md) | шлях із 11 кроків: підготовка, зустрічі, рішення, вказівки, прогнози | journey_answers, journey_meetings, journey_decisions, journey_hints, journey_findings, journey_checks, journey_sheets, forecasts |
| [`brandbook`](backend/app/modules/brandbook/README.md) | книга бренду, платформа, портрети, назви, звірка текстів | brand_platforms, brand_drafts, brand_names |
| [`finance`](backend/app/modules/finance/README.md) | собівартість, канали, рух грошей, бізнес-план, чернетка заявки | finance_models |
| [`collection`](backend/app/modules/collection/README.md) | дошка настрою, речі, матриця, зразки, попит, продажі | collection_items, item_tests, need_links, images, sales_snapshots |

`shared`: конфігурація, сесія БД, шина подій з таблицею `outbox`, промпти, обмеження частоти запитів.

`app/seed.py` є окремою командою на рівні збирання застосунку, як і `main.py`: наповнює тестовий проєкт із `backend/seed/knitwear` через `api.py` модулів і не викликає модель.

БД локально SQLite, у docker-compose і на Render PostgreSQL. Схему змінює Alembic (`backend/migrations`): під час старту `init_db` перевіряє версію бази, для наявного файлу SQLite спершу робить копію поруч (`sonar.before-….db`) і лише тоді оновлює. Чекпойнти графа лежать окремо, в SQLite-файлі `checkpoints.db`, також коли основна БД PostgreSQL.

## Залежності

Стрілка означає «імпортує `api.py`».

```
orchestration  → survey_plan, ingestion, coding, analysis, prioritization, strategy, quant,
                 competitors, knowledge, projects, llm
reporting      → survey_plan, ingestion, coding, analysis, prioritization, strategy, quant,
                 orchestration, projects
brandbook      → journey, prioritization, competitors, knowledge, search, projects, llm, methods
collection     → journey, finance, prioritization, ingestion, ideas, projects, methods
finance        → journey, projects, methods
journey        → identity, projects, llm, methods
quant          → analysis, prioritization, strategy, projects, llm, methods
ideas          → prioritization, competitors, knowledge, search, projects, llm, methods
competitors    → research, projects, llm
strategy       → prioritization, projects, llm
research       → prioritization, ingestion, identity, projects, llm, methods
prioritization → analysis, coding, ingestion, survey_plan, projects, llm, methods
analysis       → coding, ingestion, projects, llm, methods
coding         → ingestion, projects, llm, methods
knowledge      → search, llm
search         → ingestion, projects, llm, methods
survey_plan    → projects, llm, methods
ingestion      → integrations, survey_plan (лише HTTP-рівень)
HTTP-рівень    → identity
усі            → shared
```

`methods` і `llm` не залежать від предметних модулів. Контракти [import-linter](backend/.importlinter) перевіряють чистоту `methods`, незалежність `llm` і те, що `domain/` шести модулів не імпортують один одного, а `journey` не імпортує жодного предметного модуля: `cd backend && lint-imports`. Правило «лише через `api.py`» для решти шарів ці контракти не перевіряють.

Події: `ingestion` → `coding` (`FragmentChanged`, `RespondentDeleted`), `projects` → `orchestration` (`ProjectDeleting`). `FragmentsCreated` і `WaveResultsImported` публікуються без підписників. Шлях додав свої: `JourneyDecided`, `JourneySheetChanged`, `JourneyAnswersSent`, `MeetingStarting` (слухають `brandbook`, `finance`, `collection`), `HypothesisProposed` (`survey_plan`), `AudienceChanged` і `ExternalEvidenceChecked` (`prioritization`). Обробники виконуються синхронно, помилка обробника лише пишеться в лог, а подія лишається в `outbox` недоставленою.

### Запит до всіх модулів одразу

Шляху потрібні факти з усього проєкту, але імпортувати предметні модулі йому не можна. Тому крім подій є запит: `collect("JourneyFacts", …)` питає всіх, хто підписався через `answer(...)`, і складає відповіді докупи.

| Запит | Навіщо | Хто відповідає |
| --- | --- | --- |
| `JourneyFacts` | числа й ознаки, за якими рахується стан кроку і вказівки | survey_plan, ingestion, analysis, prioritization, competitors, research, brandbook, finance, collection |
| `JourneyTexts` | матеріали кроку, в яких мусить знайтися цитата моделі | analysis, prioritization, competitors, brandbook, finance, collection |
| `JourneyEvidence` | на чому тримається висновок у точці рішення | prioritization, finance, collection |
| `BookPages` | блоки сторінок книги | finance, collection |
| `ChatSources` | рішення команди для відповідей чату | brandbook |
| `ExternalContradictions` | де наукові праці суперечать висновку | research |
| `SalesNeeded` | скільки речей на місяць треба продати, щоб вийти в нуль | finance |
| `OwnCorrection` | яка частка обіцянок справдилася в минулих продажах | collection |
| `RealCost` | справжня собівартість речей із зразків і пропозицій виробників | collection |
| `PrivateTexts` | слова засновників, які не можна пускати в пошук | journey |

### Кеш читання

Екран кроку збирає факти з дев'яти модулів. Щоб не рахувати їх щоразу, функції лише для читання позначено `@until_written` ([revision.py](backend/app/shared/revision.py)): результат живе до першого запису в базу, але не довше десяти хвилин. Для SQLite враховано й зміну файлу іншим процесом. Кеш лежить у пам'яті процесу.

## Шлях бренду

Одинадцять кроків описано у файлах `journey/templates/step01.yaml` … `step11.yaml`; пакети для категорій і ситуацій лежать поряд, у `packs/`.

```
підготовка (кожен сам) ─▶ надіслати ─▶ зустріч (тема за темою) ─▶ рішення ─▶ книга бренду
                                                                      │
          наступні кроки ◀─ залежні рішення «перегляньте» ◀──────────┘
```

- Стан кроку і вказівки з позначкою `code` рахує код, модель для них не потрібна.
- Чужі відповіді сервер не віддає, доки людина не надіслала свої. Закриті відповіді не йдуть ні в модель, ні в книгу, ні у вивантаження.
- Рішення з кроків складають платформу бренду. Вона замінює текстове поле ДНК у промптах.
- У трьох точках (аудиторія, гроші, партія) друга модель шукає заперечення, не бачачи міркувань першої.
- Прогнози записуються до результату й звіряються з фактом на кроці 10.

### Дві сторони й кола людей

- Коло описує команда за тим, як людина живе. Запитання про ставлення до ідеї ознакою бути не можуть: сервер їх не приймає.
- Опис зберігається разом із переліком анкет, які на той час уже прийшли. Тому видно, хто підтверджує коло, а за ким його й намалювали.
- Бажання засновників і слова людей лежать окремо і так само окремо показані. Спільного бала, списку чи поради немає.
- Коли висновок формулюють інакше, `prioritization` публікує `ClaimReworded`: перевірки ділом, оцінки засновників і знайдені праці лишаються при ньому.

### Що йде в пошук

Кожен запит до каталогу праць або в інтернет спершу перевіряє код. Якщо в ньому трапилося ім'я учасника, назва бренду чи уривок із текстів засновників, запит не відправляється.

## Як проходить дослідження

```
audit ─▶ ingest ─▶ [рішення: дані] ─▶ codebook ─▶ [рішення: кодбук] ─▶ coding ─▶ reliability
      ─▶ themes (теми, NMF, насичення, пошук спростувань, сигнали) ─▶ insights
      ─▶ skeptic (скептик, відповідність ДНК і пріоритет, гіпотези) ─▶ [рішення: сигнали]
      ─▶ alternatives ─▶ [рішення: альтернатива] ─▶ wave2 (анкета)
```

Конвеєр є графом LangGraph з чекпойнтами `SqliteSaver` ([graph.py](backend/app/modules/orchestration/application/graph.py)). Вузли викликають `api.py` модулів, паузи на рішення людини зроблені через `interrupt()`. Рішення `rebuild` на кодбуку повертає граф до вузла кодбука, `stop` завершує прогін. Статуси етапів пишуться в `pipeline_runs`. Коли досягнуто ліміту бюджету, конвеєр стає на паузу, після помилки отримує статус `failed`, і наступний запуск продовжує з чекпойнта.

## Модель і бюджет

- Основна модель `claude-opus-5-6`. Друга, `claude-sonnet-5-6`, виконує другого кодувальника, пошук спростувань, скептика, контраргументи, перевірку відповідей чату і пілот анкети.
- Виклики йдуть через `llm.get_gateway().run(...)`: перевірка ліміту ($50 спільно на всі проєкти, $8 на прогін конвеєра), структурований вивід за Pydantic-схемою, перевірка `stop_reason`, один повтор, журнал токенів і вартості.
- Великі стабільні блоки (кодбук, корпус) передаються як `cached_context` з `cache_control`.
- Серверний fallback (`server-side-fallback-2026-07-01`) підхоплює запит, якщо модель відмовить через класифікатор безпеки.
- `LLM_MODE=fake` вмикає офлайн-режим на правилах. На ньому працюють автотести і демо без ключа.

## Критичність до даних

Що заважає хибному висновку пройти далі.

| Захист | Як працює |
| --- | --- |
| Перевірка цитат кодом | Цитата має дослівно бути у фрагменті (без урахування регістру, з нормалізацією пробілів, лапок, апострофів). Так перевіряються кодування, спростування і глибинний шар. У чаті непідтверджена цитата позначається `verified: false` |
| Другий кодувальник | Інша модель незалежно кодує всі фрагменти, рахуються каппа по кодах і альфа Кріппендорфа |
| Самоперевірка спірних кодів | Код, який поставив лише перший кодувальник, основна модель ще раз звіряє з визначенням. Відхилений не йде в докази |
| Пошук спростувань | Окремий прохід другої моделі по всьому корпусу лише за протилежним досвідом |
| Навідні питання | Відповіді на питання з навідним формулюванням чи припущенням видно, але в рівень вони не рахуються |
| Дублікати | Анкети, що майже повністю повторюють одна одну, рахуються як одна людина |
| Незвірені розшифровки | Не беруть участі в тріангуляції |
| Протидокази | Від 25% людей рівень знижується на один, від 50% висновок стає гіпотезою |
| Поріг випадкового сигналу | Якщо людей, на яких зійшлися обидва кодувальники, менше за біноміальний поріг (не менше 3), а людина не підтвердила трьох, сигнал лишається гіпотезою |
| Довіра за мотивами CERQual | Словесна оцінка з причинами за чотирма компонентами |
| Скептик | Факторизований CoVe: на перевірочні питання модель відповідає за цитатами, не бачачи висновку. Вердикт може лише знизити рівень |
| NMF | Тема порівнюється з порогом випадкового збігу |
| Свої й незнайомі | Висновок, що тримається лише на своїй аудиторії, не піднімається вище «сигналу» |
| Вид твердження | Досвід, причина або майбутнє. Слова про майбутнє не піднімаються вище «сигналу», навіть коли анкети й інтерв'ю збіглися |
| Перевірка ділом | Поріг записано до результату, «пройдено» рахує код. Замало людей означає «даних замало», а не провал |
| Запас міцності | Скільки людей мають відповісти інакше, щоб висновок змінився |
| Наукові праці | Шукаються після наших висновків, з каталогу OpenAlex і Crossref, без назви бренду й чисел у запиті. Рівень не піднімають, суперечність знижує довіру щонайбільше на крок |
| Зв'язки між відповідями | Точний тест Фішера з поправкою на кількість порівнянь. Показано як «може бути збіг», на рівень не впливають |
| Людина | Чотири точки рішення, відхилені людиною сигнали далі не йдуть |

Межі цих захистів:

- Скептик перевіряє до 12 верхніх сигналів.
- Навідні питання визначаються за `question_id`, тобто у формах. Репліки txt, docx і розшифровок його не мають.
- Протидокази з поля `counter_fragment_ids` теми беруться з тексту фрагмента за id, який назвала модель. Код перевіряє лише, що такий фрагмент є.
- Підняти рівень після побудови можуть друга хвиля (з 2 на 3) і поведінковий тест (до 4).

## Помилки, ліміти, статика

- `402`: вичерпано бюджет. `502`: модель не відповіла як слід або недоступна. Конвеєр працює у фоні, тому для нього ці помилки видно в стані конвеєра.
- `429` з `Retry-After: 60`: понад 10 спроб входу або понад 30 платних POST-запитів за хвилину з однієї адреси (`chat`, `research`, `pipeline/run`, `audit/run`, `pilot`, `assess`, `analyze`, `check`). Лічильник у пам'яті процесу. За проксі адреса може бути спільною для всіх.
- Статика: `safe_static` віддає лише файли всередині `frontend/dist`, шлях із `..` за межі не виходить. `assets/` кешуються на рік, `index.html` не кешується, невідомий шлях під `api/` дає 404.
- `documents_block` знешкоджує службові теги (`fragment`, `documents`, `codebook`, `system`, `claims`, `signals`) у тексті відповідей, щоб респондент не міг закрити блок даних. Це стосується лише тексту фрагментів у цьому блоці, не JSON-блоків з цитатами і не документів бази знань.

## Дані й приватність

- Знеособлення відбувається під час імпорту, до будь-якого виклику моделі: телефони, email, нікнейми, посилання, імена зі списку респондентів і власні імена за словником pymorphy3.
- Перша точка рішення конвеєра: людина перевіряє знеособлення і ролі дикторів, перш ніж дані підуть у модель.
- Анкети з віком «до 18» відкидаються на етапі імпорту.
- Доступ до проєкту перевіряється за `project_id` і роллю користувача. Ліміт і сума витрат у `/api/llm/budget` спільні для всіх.
- З БД, відмінною від SQLite, застосунок не стартує зі стандартним `JWT_SECRET`.
