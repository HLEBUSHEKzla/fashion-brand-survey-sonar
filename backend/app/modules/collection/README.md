# collection

## Призначення

Речі бренду від ідеї до продажу. Картка речі одна на весь шлях: спершу роль і «для кого», потім посадка, матеріал і розміри, далі тести, попит, рішення, продажі.

- **Нитка.** Річ пов'язують із потребою людей із дослідження. Екран «Чому вона існує» показує ланцюг від припущення до продажу і порожні місця в ньому. Річ без потреби дозволена, але називається «наше рішення».
- **Набори.** Код перебирає всі поєднання речей у межах бюджету партії і показує три, що закривають найбільше потреб.
- **Зразки.** Поріг тесту пишуть до результату, час запису зберігається. Змінений після результату поріг видно всім. Вподобання, запис і гроші рахуються окремо.
- **Голоси.** Чужі голоси за речі видно лише після власного.
- **Партія.** Рішення про партію стає прогнозом, який потім звіряється зі знімком продажів. Сторінка «Партія замовлена» показує, що вирішили, на чому воно тримається і що лишилося здогадом.
- **Продажі.** Таблиця CSV або XLSX. Стовпчики з іменами, телефонами й адресами відкидаються до запису в базу.
- **Відгуки.** Тексти покупців лежать у таблиці кроку `reviews` поруч із нашими обіцянками. Імена, телефони й пошту прибирає `Anonymizer` ще до запису.

## Сутності

`collection_items`, `item_tests`, `need_links`, `images` (файли лежать у базі), `sales_snapshots`.

## Публічний API (`api.py`)

- `add_item`, `update_item`, `decide_item`, `items_of`, `totals`
- `link`, `matrix`, `why`
- `add_test`, `set_result`, `save_demand`, `samples`
- `add_image`, `import_sales`
- `ordered`, `add_reviews`

HTTP: `GET /collection/ordered`, `GET` і `POST /collection/reviews`, `DELETE /collection/reviews/{at}`; у `GET /collection` є `season`, у `GET /collection/samples` — `fivefold`, у `GET /collection/sales` — `full_price` і `kept_wrong`.

## Події

Слухає `JourneyDecided` (рішення про партію записує прогнози) і `JourneySheetChanged` (прибирає особисте з відгуків). Відповідає на `JourneyFacts`, `JourneyTexts`, `JourneyEvidence` (рішення ③), `BookPages`, `RealCost` (справжня собівартість для `finance`), `OwnCorrection` (скільки обіцянок стали покупками, для `prioritization`).

## Залежності

`journey`, `finance`, `prioritization`, `ideas`, `ingestion`, `methods`, `projects`, `identity` (HTTP), `shared`.

## Приклад

```python
coat = add_item(s, pid, "Дощовик", "base")
link(s, pid, coat.id, "Капюшон закриває огляд", 9, "турбота")
why(s, pid, coat.id)["chain"]
```
