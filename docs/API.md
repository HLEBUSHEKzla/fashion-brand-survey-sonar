# API Сонара

Базова адреса локально: `http://127.0.0.1:8000`. Інтерактивна документація: `/docs` (Swagger) і `/redoc`.
Без авторизації працюють `/api/auth/login`, `/api/auth/refresh`, `/api/methods` і `/health`. Решта вимагає заголовок `Authorization: Bearer <access_token>`.
Доступ до проєкту перевіряється за `project_id` і роллю (`viewer` < `founder` < `analyst` < `owner`). У таблицях колонка «Роль» показує мінімальну. `founder` — засновник бренду, `analyst` — ведучий.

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

Обмеження частоти (POST, на адресу за хвилину): вхід 10, платні дії разом 30 (`chat`, `research`, `research/literature`, `pipeline/run`, `audit/run`, `pilot`, `assess`, `analyze`, `check`, `clarify`, `materials`, `meeting`, `objections`, `book/checks`, `book/people`, `book/propositions`).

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
| POST | `/api/projects` | будь-хто | створити проєкт `{name, description, category}`, автор стає власником |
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
| POST | `/competitors` | founder | `{name, tier, url, notes}`; tier: mass, mid, niche, premium, luxury |
| POST | `/competitors/{competitor_id}/analyze?web=false` | founder | профіль конкурента, `web=true` додає пошук |
| PATCH | `/competitors/{competitor_id}` | founder | правка |
| DELETE | `/competitors/{competitor_id}` | founder | видалити |
| POST | `/research` | analyst | `{query}` → пошук в інтернеті |
| GET | `/research` | viewer | збережені пошуки |

<!-- шлях -->
## Шлях бренду: кроки, зустрічі, рішення

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/journey` | viewer | усі кроки: стан, що вирішено, що змінилося |
| GET | `/journey/map` | viewer | увесь шлях: запитання, теми, робочі екрани й мінімум кожного кроку |
| GET | `/journey/steps/{n}` | viewer | екран кроку: головна дія, вказівки, усе, що є на кроці, і чого бракує |
| GET | `/journey/steps/{n}/prepare` | viewer | запитання для підготовки і власні відповіді |
| PUT | `/journey/steps/{n}/answers/{question_id}` | founder | зберегти чернетку відповіді · `{text, value, unknown}` |
| POST | `/journey/steps/{n}/answers/send` | founder | надіслати: після цього видно відповіді інших |
| POST | `/journey/steps/{n}/clarify` | founder | одне уточнення до розмитої відповіді |
| POST | `/journey/answers/{question_id}/open` | founder | відкрити закриту відповідь команді або закрити знову · `{opened}` |
| POST | `/journey/steps/{n}/materials` | founder | скласти підготовку з готового документа; автор перевіряє кожну відповідь · multipart `{file}` |
| POST | `/journey/steps/{n}/meeting` | founder | почати зустріч або відкрити завершену на темі `{topic_id}` |
| GET | `/journey/steps/{n}/meeting` | viewer | теми за порядком, відповіді поруч, розбіжності |
| POST | `/journey/steps/{n}/meeting/move` | founder | перейти до теми · `{position}` |
| POST | `/journey/steps/{n}/meeting/close` | founder | завершити зустріч |
| POST | `/journey/steps/{n}/topics/{topic_id}/opinion` | founder | своя думка до спільного рішення; чужі видно після власної · `{text, option}` |
| POST | `/journey/steps/{n}/topics/{topic_id}/objections` | founder | заперечення до рішення в трьох точках |
| POST | `/journey/steps/{n}/topics/{topic_id}/decide` | founder | записати рішення: вирішено, свідомо ні, перевіримо · `{outcome, statement, option, reason, ground}` |
| GET | `/journey/steps/{n}/topics/{topic_id}/history` | viewer | попередні версії рішення |
| POST | `/journey/decisions/{decision_id}/keep` | founder | лишити рішення, хоча підстава змінилася, із причиною · `{reason}` |
| POST | `/journey/decisions/{decision_id}/still` | founder | відповідь «так» на «досі подобається?» |
| GET | `/journey/steps/{n}/summary` | viewer | підсумок зустрічі |
| POST | `/journey/steps/{n}/hints/check` | founder | вказівки, для яких потрібна модель |
| POST | `/journey/steps/{n}/hints/{code}/dismiss` | founder | відхилити вказівку з причиною · `{reason, meeting}` |
| POST | `/journey/steps/{n}/hints/{code}/seen` | founder | вказівку прочитано |
| GET | `/journey/hints/dismissed` | analyst | що відхиляли й чому |
| GET | `/journey/sheets/{key}` | viewer | листок кроку: заповнені поля |
| PUT | `/journey/sheets/{key}` | founder | зберегти листок · `{data}` |
| GET | `/journey/open-questions` | viewer | що обіцяли перевірити й ще не перевірили |
| GET | `/journey/forecasts` | viewer | прогнози команди і бал Браєра |
| POST | `/journey/forecasts/{forecast_id}` | founder | що сталося насправді · `{came_true, happened}` |
| GET | `/journey/packs` | viewer | додаткові набори запитань |
| PUT | `/journey/packs` | founder | увімкнути набори · `{ids}` |

## Шлях бренду: люди, слова й вчинки

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/plan/checks` | viewer | чи питає анкета про минуле, яких перевірок бракує |
| POST | `/plan/draft` | founder | чернетка анкети з припущень |
| POST | `/plan/checks/{kind}` | founder | додати запитання-перевірку; kind: certainty, style, repeat, knows_brand, last_purchase |
| PUT | `/plan/questions/{question_id}/version` | founder | друге формулювання: половина людей бачить одне, половина інше · `{text_b}` |
| GET | `/people` | viewer | скільки своїх, незнайомих і неповнолітніх; самих відповідей немає |
| PUT | `/people/audience` | founder | хто знав бренд; audience: own, strangers, unknown · `{codes, audience}` |
| GET | `/people/compare` | viewer | чи відповідають свої інакше за незнайомих |
| GET | `/people/over-time` | viewer | чи змінилися відповіді від минулого опитування |
| GET | `/ours` | viewer | кола людей, зачіпки, кого ще не чули |
| PUT | `/ours` | founder | описати кола; порожній список означає «ще не знаємо» · `{circles, reason}` |
| GET | `/sides` | viewer | бажання засновників і слова людей двома сторонами; чужі оцінки закрито до власних |
| PUT | `/sides/wishes` | founder | наскільки це важливо, від 0 до 3 · `{point, wish}` |
| POST | `/sides/vision` | founder | додати своє, про що люди не говорили · `{text}` |
| DELETE | `/sides/vision/{point_id}` | founder | прибрати своє |
| POST | `/sides/clashes` | founder | позначити, що одне заважає іншому · `{a, b, note}` |
| DELETE | `/sides/clashes/{clash_id}` | founder | зняти позначку |
| GET | `/links` | viewer | зв'язки між відповідями з поправкою на кількість спроб |
| GET | `/words?needed=` | viewer | сім перевірок слів і запас міцності; needed — потрібна частка покупців |
| PUT | `/signals/{signal_id}/kind` | analyst | вид твердження: experience, cause, future · `{kind}` |
| GET | `/assumptions` | viewer | черга припущень |
| PUT | `/assumptions/{hypothesis_id}` | founder | важливість і яка відповідь доведе помилку · `{importance, wrong_if}` |
| GET | `/behavior-tests` | viewer | перевірки ділом |
| POST | `/behavior-tests` | founder | записати пороги до перевірки; `rung` — сходинка від 1 до 7 · `{claim, rung, what, p0, p1, planned, audience, one_detail}` |
| PUT | `/behavior-tests/{test_id}/result` | founder | скільки побачили й скільки зробили · `{seen, did, note}` |
| DELETE | `/behavior-tests/{test_id}` | founder | прибрати перевірку без результату |
| GET | `/competitors/prices` | viewer | найменша, середня й найбільша ціна за категоріями |
| POST | `/competitors/import` | founder | конкуренти з таблиці CSV · multipart `{file}` |
| GET | `/research/literature` | viewer | звірка висновків із науковими працями |
| POST | `/research/literature` | founder | знайти праці «за» і «проти» для вибраних припущень · `{texts}` |

## Книга бренду

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/book?view=` | viewer | уся книга; view: all, designer, lawyer, maker, investor |
| GET | `/book.docx?view=&page=` | viewer | книга або одна сторінка документом Word |
| GET | `/book/platform` | viewer | платформа й її версії |
| GET | `/book/checks` | viewer | попередні звірки тексту з домовленостями |
| POST | `/book/checks` | founder | звірити текст із межами, цінностями й тоном · `{text, title}` |
| GET | `/book/people` | viewer | портрети, шлях клієнта, архетипи |
| POST | `/book/people` | founder | скласти чернетки портретів із цитат |
| PATCH | `/book/people/{portrait_id}` | founder | виправити портрет: дописане стоїть як «дописали ви» · `{name, situation, drop, guess, add}` |
| GET | `/book/doubts` | viewer | сумніви клієнтів і чи є на них відповідь |
| GET | `/book/propositions` | viewer | варіанти «чому саме ми» |
| POST | `/book/propositions` | founder | скласти варіанти з «за» і «проти» |
| GET | `/book/names` | viewer | назви з перевірками й балами |
| POST | `/book/names` | founder | додати назву · `{name, meaning}` |
| PATCH | `/book/names/{name_id}` | founder | стан або сенс назви · `{status, meaning}` |
| DELETE | `/book/names/{name_id}` | founder | прибрати назву |
| PUT | `/book/names/{name_id}/checks/{kind}` | founder | результат перевірки; kind: exact, similar, domain, social, sound, languages · `{result, note, classes}` |
| POST | `/book/names/{name_id}/heard` | founder | що спало на думку людині, яка почула назву · `{who, words}` |
| PUT | `/book/names/{name_id}/scores` | founder | власні оцінки за критеріями · `{points}` |

## Гроші

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/money` | viewer | числа, канали, вихід у нуль, рух грошей, сценарії |
| PUT | `/money/numbers/{key}` | founder | число з розкидом, точністю й джерелом · `{value, bad, good, precision, source}` |
| PUT | `/money/channels` | founder | канали продажу з їхніми відсотками · `{channels}` |
| GET | `/money/try?price=` | viewer | що буде за іншої ціни, без збереження |
| GET | `/money/plan` | viewer | бізнес-план із того, що вже вирішено |
| GET | `/money/grant` | viewer | чернетка заявки на грант |
| GET | `/money/plan.docx` | viewer | бізнес-план документом Word |
| GET | `/money/grant.docx` | viewer | заявка документом Word |
| GET | `/money/model.xlsx` | viewer | фінансова модель із робочими формулами |

## Колекція, зразки, продажі

| Метод | Шлях | Роль | Що робить |
| --- | --- | --- | --- |
| GET | `/collection` | viewer | речі, матриця, бюджет, дошка настрою |
| POST | `/collection/items` | founder | додати річ · `{name, role, about}` |
| PATCH | `/collection/items/{item_id}` | founder | картка, числа, роль речі · `{name, role, ours, card, numbers, after}` |
| DELETE | `/collection/items/{item_id}` | founder | прибрати річ |
| PUT | `/collection/items/{item_id}/verdict` | founder | у партію, доопрацювати чи прибрати · `{verdict, reason}` |
| POST | `/collection/items/{item_id}/rounds` | founder | коло правок і скільки воно коштувало · `{what, spent}` |
| POST | `/collection/items/{item_id}/worn` | founder | хто носив, скільки днів, що заважало · `{who, audience, days, note}` |
| DELETE | `/collection/items/{item_id}/{kind}/{at}` | founder | прибрати запис; kind: rounds, worn |
| PUT | `/collection/items/{item_id}/demand` | founder | попит: побачили, записалися, заплатили |
| GET | `/collection/items/{item_id}/why` | viewer | нитка від людини до речі |
| GET | `/collection/items/{item_id}/quantity?expect=&spread=&leftover=` | viewer | скільки шити за ціною помилки |
| POST | `/collection/items/{item_id}/tests` | founder | додати тест із порогом · `{name, threshold, must}` |
| POST | `/collection/items/{item_id}/tests/usual` | founder | додати звичайні тести категорії |
| PUT | `/collection/tests/{test_id}/threshold` | founder | поріг; зміна після результату потребує причини · `{threshold, must, why}` |
| PUT | `/collection/tests/{test_id}/result` | founder | результат тесту · `{result, passed}` |
| DELETE | `/collection/tests/{test_id}` | founder | прибрати тест |
| GET | `/collection/samples` | viewer | зразки: тести, носіння, правки, попит |
| GET | `/collection/needs` | viewer | матриця «потреба × річ» |
| PUT | `/collection/needs` | founder | сила зв'язку потреби й речі · `{item_id, need, strength, value}` |
| GET | `/collection/combos?seed=` | viewer | набори речей у межах бюджету |
| POST | `/collection/images` | founder | картинка на дошку або до речі · multipart `{file, caption, source, kind, item_id}` |
| GET | `/collection/images/{image_id}` | viewer | файл картинки |
| PATCH | `/collection/images/{image_id}` | founder | підпис, джерело, прибрати з дошки · `{caption, source, archived}` |
| DELETE | `/collection/images/{image_id}` | founder | видалити картинку |
| GET | `/collection/sales` | viewer | продажі, розміри, прогнози поруч із фактом |
| POST | `/collection/sales` | founder | знімок продажів із таблиці · multipart `{file, day, season_weeks, buyers, repeat, asked_for}` |
| DELETE | `/collection/sales/{snapshot_id}` | founder | прибрати знімок |
| GET | `/collection/ordered` | viewer | сторінка «Партія замовлена» |
| GET | `/collection/reviews` | viewer | відгуки покупців |
| POST | `/collection/reviews` | founder | додати відгук · `{text, about}` |
| DELETE | `/collection/reviews/{at}` | founder | прибрати відгук |
| GET | `/collection/spec.docx` | viewer | технічні завдання на зразки |
| GET | `/collection/matrix.xlsx` | viewer | матриця колекції таблицею |
<!-- /шлях -->

## Звіт, методики, бюджет

| Метод | Шлях | Що робить |
| --- | --- | --- |
| GET | `/api/projects/{project_id}/report.md` | звіт у Markdown (viewer) |
| GET | `/api/projects/{project_id}/export/{table}.csv` | таблиці `signals`, `kano`, `decisions`, `codings`, `alternatives` (viewer) |
| GET | `/api/methods` | реєстр методик з версією |
| GET | `/api/llm/budget` | витрачено по всіх проєктах, ліміти, розбивка за задачами |
| GET | `/api/llm/calls` | останні 100 викликів у проєктах користувача |
| GET | `/health` | перевірка стану |
