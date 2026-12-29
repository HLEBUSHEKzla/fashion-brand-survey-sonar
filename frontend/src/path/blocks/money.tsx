import { useEffect, useMemo, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Loose } from '@/lib/utils'
import { toNumber } from '../AnswerField'
import { decimal, MainButton, money, More, SaveNote, share, useAutosave } from '../bits'
import type { BlockProps } from './kit'
import { H, Loaded, Pick, Quiet, Table, useBlock, useDo } from './kit'
import { Soon } from './soon'

const val = (v: number | null | undefined) => (v === null || v === undefined ? '' : String(v))

/** Числа: спершу одне наступне, решта списком. Біля кожного — де його взяти і наскільки воно точне. */
export function Numbers() {
  const { q } = useBlock('/money')
  const [open, setOpen] = useState('')
  return (
    <Loaded q={q}>
      {(d) => {
        const next = d.asked.find((a: Loose) => a.id === (open || (typeof d.next === 'string' ? d.next : d.next?.id)))
        const groups = [...new Set(d.asked.map((a: Loose) => a.group))] as string[]
        return (
          <div className="flex flex-col gap-10">
            <p className="text-lg">
              {d.lacking.length ? `Бракує: ${names(d.lacking)}.` : 'Усе потрібне для рахунку є.'} {d.missing.length > 0 && `Часто забувають: ${names(d.missing)}.`}
            </p>
            {next && <NumberForm key={next.id} a={next} d={d} onSaved={(v) => (setOpen(''), q.setData(v))} />}
            {groups.map((g) => (
              <section key={g} className="flex flex-col gap-3">
                <H>{g}</H>
                <Table
                  caption={g}
                  head={['Що', 'Скільки', 'Наскільки точно']}
                  rows={d.asked
                    .filter((a: Loose) => a.group === g)
                    .map((a: Loose) => {
                      const n = d.numbers[a.id]
                      return [
                        <button key="b" type="button" className="cursor-pointer text-left underline underline-offset-4" onClick={() => (setOpen(a.id), window.scrollTo({ top: 0 }))}>
                          {a.title}
                        </button>,
                        n ? `${Number(n.value).toLocaleString('uk-UA')} ${a.unit}` : '—',
                        n ? d.precision[n.precision] : '',
                      ]
                    })}
                />
              </section>
            ))}
            <Channels channels={d.channels} />
            <Quiet>Ці числа бачать лише учасники проєкту. До моделі вони не потрапляють.</Quiet>
          </div>
        )
      }}
    </Loaded>
  )
}

const names = (xs: (string | Loose)[]) => xs.map((x) => (typeof x === 'string' ? x : x.title).toLowerCase()).join(', ')

function NumberForm({ a, d, onSaved }: { a: Loose; d: Loose; onSaved: (v: Loose) => void }) {
  const { api, take } = useBlock('/money')
  const had = d.numbers[a.id] ?? {}
  const [value, setValue] = useState(val(had.value))
  const [bad, setBad] = useState(val(had.bad))
  const [good, setGood] = useState(val(had.good))
  const [precision, setPrecision] = useState(had.precision ?? 'guess')
  const [source, setSource] = useState(had.source ?? '')
  const { run, busy, Err } = useDo()
  return (
    <form
      className="flex max-w-xl flex-col gap-4 rounded-lg border-2 border-primary p-6"
      onSubmit={(e) => {
        e.preventDefault()
        void run(() => api.put(`/money/numbers/${a.id}`, { value: toNumber(value), bad: bad ? toNumber(bad) : null, good: good ? toNumber(good) : null, precision, source }).then(onSaved))
      }}
    >
      <label htmlFor="number" className="font-serif text-2xl">
        {a.title}
      </label>
      <p>{a.what}</p>
      <Quiet>Де взяти: {a.where}</Quiet>
      {a.often_forgotten && <Quiet>{a.often_forgotten}</Quiet>}
      <div className="flex items-center gap-3">
        <Input id="number" className="w-44" inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} />
        {a.unit}
      </div>
      {a.uncertain && (
        <div className="flex flex-wrap gap-4">
          <label className="flex flex-col gap-2">
            Якщо пощастить менше
            <Input className="w-40" inputMode="decimal" value={bad} onChange={(e) => setBad(e.target.value)} />
          </label>
          <label className="flex flex-col gap-2">
            Якщо все складеться
            <Input className="w-40" inputMode="decimal" value={good} onChange={(e) => setGood(e.target.value)} />
          </label>
        </div>
      )}
      <Pick label="Звідки це число" value={precision} onChange={setPrecision} options={Object.entries(d.precision)} />
      <Input aria-label="Хто сказав або де записано" placeholder="Хто сказав або де записано" value={source} onChange={(e) => setSource(e.target.value)} />
      <Err />
      <MainButton type="submit" className="w-fit" disabled={!take || busy || Number.isNaN(toNumber(value))}>
        Записати
      </MainButton>
    </form>
  )
}

const CHANNEL: [string, string][] = [
  ['share', 'Частка продажів, %'],
  ['commission', 'Комісія, %'],
  ['delivery', 'Доставка вашим коштом, грн'],
  ['cod', 'Післяплата з кожної речі, грн'],
]

function Channels({ channels }: { channels: Loose[] }) {
  const { api, take } = useBlock('/money')
  const [rows, setRows] = useState<Loose[]>(() => (channels.length ? channels.map((c) => ({ ...c, ...Object.fromEntries(CHANNEL.map(([k]) => [k, val(c[k])])) })) : [{ name: '', share: '100' }]))
  const [error, setError] = useState('')
  const { state, change } = useAutosave<Loose[]>((v) =>
    api
      .put('/money/channels', { channels: v.filter((c) => c.name.trim()).map((c) => ({ name: c.name, ...Object.fromEntries(CHANNEL.map(([k]) => [k, toNumber(c[k] ?? '') || 0])) })) })
      .then(() => setError(''))
      .catch((e: Error) => {
        setError(e.message)
        throw e
      }),
  )
  const put = (next: Loose[]) => {
    setRows(next)
    change(next)
  }
  return (
    <fieldset disabled={!take} className="flex flex-col gap-4">
      <legend className="mb-2 font-serif text-2xl">Де продаватимете</legend>
      <Quiet>Один канал може годувати, а інший з’їдати прибуток. Середнє це ховає.</Quiet>
      {rows.map((c, i) => (
        <div key={i} className="grid items-end gap-3 border-t border-border pt-4 sm:grid-cols-5">
          <label className="flex flex-col gap-1">
            Канал
            <Input value={c.name} onChange={(e) => put(rows.map((x, k) => (k === i ? { ...x, name: e.target.value } : x)))} />
          </label>
          {CHANNEL.map(([key, title]) => (
            <label key={key} className="flex flex-col gap-1">
              {title}
              <Input inputMode="decimal" value={c[key] ?? ''} onChange={(e) => put(rows.map((x, k) => (k === i ? { ...x, [key]: e.target.value } : x)))} />
            </label>
          ))}
          {rows.length > 1 && (
            <button type="button" className="w-fit cursor-pointer underline underline-offset-4" onClick={() => put(rows.filter((_, k) => k !== i))}>
              Прибрати
            </button>
          )}
        </div>
      ))}
      <div className="flex items-center gap-6">
        <Button variant="outline" size="sm" onClick={() => setRows([...rows, { name: '' }])}>
          Додати канал
        </Button>
        {error ? <p role="alert">{error}</p> : <SaveNote state={state} />}
      </div>
    </fieldset>
  )
}

/** Що виходить з грошима. На зустрічі кожна тема показує лише свою частину. */
export function Money({ topic }: BlockProps) {
  const part = topic?.helper?.split(':')[1]
  const { q } = useBlock('/money')
  return (
    <Loaded q={q}>
      {(d) => {
        const r = d.result
        if (!r) return <Soon of="money">Ще бракує чисел: {names(d.lacking.length ? d.lacking : ['собівартість і ціна'])}.</Soon>
        const show = (k: string) => !part || part === k
        return (
          <div className="flex flex-col gap-10">
            {show('cost') && (
              <section className="flex flex-col gap-2">
                <H>Одна річ коштує вам {money(r.cost)}</H>
                <Quiet>Сировина, робота, пакування, запас на брак і подорожчання.</Quiet>
              </section>
            )}
            {(show('price') || show('left')) && <Price r={r} editable={show('price')} own={Boolean(d.numbers.target_markup)} />}
            {part === 'price' && <OwnMarkup d={d} onSaved={q.setData} />}
            {show('left') && (
              <section className="flex flex-col gap-3">
                <H>{r.left > 0 ? `З однієї речі лишається ${money(r.left)}` : `Кожна річ дає збиток ${money(-r.left)}`}</H>
                <Table caption="Скільки лишається за каналами" head={['Канал', 'Частка продажів', 'Лишається з речі']} rows={r.channels.map((c: Loose) => [c.name, `${c.share}%`, money(c.left)])} />
                {r.left <= 0 && <p>Більше продажів лише збільшить збиток.</p>}
              </section>
            )}
            {show('start') && (
              <section className="flex flex-col gap-2">
                <H>На старт треба {money(r.need)}</H>
                <p>
                  Із них сам запуск {money(r.launch)}, решта — витрати, доки продажі не почнуть годувати бренд. Із запасом на несподіванки {money(r.need_with_reserve)}.
                </p>
              </section>
            )}
            {show('zero') && (
              <section className="flex flex-col gap-2">
                <H>{r.break_even ? `У нуль виходите від ${r.break_even.units} речей на місяць` : 'У нуль за таких чисел не вийти'}</H>
                {r.break_even && <Quiet>Це {money(r.break_even.revenue)} виручки. Менше — і місяць збитковий.</Quiet>}
              </section>
            )}
            {part === 'again' && <Again a={d.again} />}
            {!part && d.again && <Again a={d.again} />}
            {(show('slow') || show('again')) && <Scenarios r={(part === 'again' && d.again?.result) || r} onlyAgain={part === 'again'} />}
            {show('half') && <Half />}
            {!part && r.drivers.length > 0 && (
              <section className="flex flex-col gap-2">
                <H>Де помилка коштує найдорожче</H>
                <ul className="flex flex-col gap-1">
                  {r.drivers.slice(0, 3).map((x: Loose) => (
                    <li key={x.key}>
                      {d.asked.find((a: Loose) => a.id === x.key)?.title ?? x.key}: помилка на 10% змінює заробіток з речі на {share(x.effect)}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {!part && d.chances && (
              <p>
                Якщо перебрати тисячі поєднань ваших «гірше» і «краще», гроші закінчуються у {share(d.chances.out_of_money)} випадків. Точніше за самі оцінки це не буде.
              </p>
            )}
            {!part && (
              <More title="Своя націнка і знижка">
                <OwnMarkup d={d} onSaved={q.setData} />
                <Discount d={d} onSaved={q.setData} />
              </More>
            )}
            {!part && <Downloads />}
          </div>
        )
      }}
    </Loaded>
  )
}

/** Гроші після зразків: спершу висновок, потім «було в плані» і «стало» поруч. */
function Again({ a }: { a: Loose | null }) {
  if (!a) return <p className="text-lg">Справжньої собівартості ще немає. Впишіть її в картку речі, коли зразок готовий, і тут стане видно різницю з планом.</p>
  const row = (k: string) => a.rows.find((x: Loose) => x.key === k)
  const left = row('left')
  const say = (x: Loose, v: number | null) => (v === null ? 'не вийти' : x.unit === 'грн' ? money(v) : x.unit ? `${v} ${x.unit}` : decimal(v))
  const less = Math.round(left.now) < Math.round(left.was)
  return (
    <section className="flex flex-col gap-3">
      <H>
        {Math.round(left.now) === Math.round(left.was) ? `З речі лишається стільки ж, як у плані: ${money(left.now)}` : `З речі тепер лишається ${money(left.now)}, ${less ? 'менше' : 'більше'}, ніж у плані`}
      </H>
      <Table caption="Було в плані і стало після зразків" head={['Що', 'Було в плані', 'Стало']} rows={a.rows.filter((x: Loose) => x.key !== 'price' || Math.round(x.was) !== Math.round(x.now)).map((x: Loose) => [x.title, say(x, x.was), say(x, x.now)])} />
      <Quiet>{a.items === a.of ? 'Собівартість справжня, зі зразків, з урахуванням кількості кожної речі.' : `Справжню собівартість знаємо для ${a.items} з ${a.of} речей. Для решти взято пропозицію виробника.`} Бізнес-план уже рахує з нею.</Quiet>
    </section>
  )
}

/** Число, яке питають не одразу, а на своєму кроці: бажана націнка, знижка. */
export function LaterNumber({ k, d, title, unit, hint, onSaved }: { k: string; d: Loose; title: string; unit: string; hint: string; onSaved: (v: Loose) => void }) {
  const { api, take } = useBlock('/money')
  const [value, setValue] = useState(val(d.numbers[k]?.value))
  const { run, busy, Err } = useDo()
  const wrong = value.trim() !== '' && Number.isNaN(toNumber(value))
  if (!take) return null
  return (
    <form
      className="flex max-w-xl flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        void run(() => api.put<Loose>(`/money/numbers/${k}`, { value: value.trim() ? toNumber(value) : null }).then(onSaved))
      }}
    >
      <label htmlFor={`later-${k}`} className="font-bold">
        {title}
      </label>
      <div className="flex flex-wrap items-center gap-3">
        <Input id={`later-${k}`} className="w-28" inputMode="decimal" aria-describedby={`later-${k}-h`} value={value} onChange={(e) => setValue(e.target.value)} />
        {unit}
        <Button type="submit" variant="outline" disabled={busy || wrong || value === val(d.numbers[k]?.value)}>
          Порахувати
        </Button>
      </div>
      <p id={`later-${k}-h`} className="text-muted-foreground">
        {hint}
      </p>
      <Err />
    </form>
  )
}

const OwnMarkup = ({ d, onSaved }: { d: Loose; onSaved: (v: Loose) => void }) => (
  <LaterNumber k="target_markup" d={d} title="Яка націнка вам потрібна" unit="" hint="3,3 — досвід курсу, а не закон. Впишіть своє число, і Сонар порівнюватиме з ним." onSaved={onSaved} />
)

/** Ціна знижки: у скільки разів більше треба продати, щоб заробити стільки ж. */
export function Discount({ d, onSaved }: { d: Loose; onSaved: (v: Loose) => void }) {
  const x = d.discount
  return (
    <section className="flex flex-col gap-3">
      {x && (
        <p className="text-lg">
          Знижка {share(x.discount)} лишає з речі {money(x.margin_discounted)} замість {money(x.margin)}.
          {x.times ? ` Щоб заробити стільки ж, продати треба в ${decimal(x.times)} раза більше.` : ' Скільки не продавай, це збиток.'}
        </p>
      )}
      {d.result && <LaterNumber k="discount" d={d} title="Яку знижку думаєте зробити" unit="%" hint="Нічого не змінить у цінах. Лише покаже, чого знижка коштує." onSaved={onSaved} />}
    </section>
  )
}

/** Ціни довкола: конкуренти й межі, які називали люди. Чого не знаємо, того не показуємо. */
function Around() {
  const rivals = useBlock<Loose[]>('/competitors/prices').q.data ?? []
  const said = useBlock('/words').q.data?.price
  if (!rivals.length && !said) return <Quiet>Цін конкурентів і відповідей людей про ціну ще немає.</Quiet>
  return (
    <ul className="flex flex-col gap-1">
      {rivals.map((c) => (
        <li key={c.category}>
          {c.category[0].toUpperCase() + c.category.slice(1)} в інших: від {money(c.min)} до {money(c.max)}, посередині {money(c.median)}
        </li>
      ))}
      {said && (
        <li>
          Люди називали близько {money(said.named)}
          {said.high ? `, щонайбільше ${money(said.high)}` : ''}. На словах зазвичай обіцяють більше, ніж платять: з поправкою це {money(said.corrected)}
        </li>
      )}
    </ul>
  )
}

/** Ціну можна пересунути й одразу побачити, що зміниться. Нічого не зберігається, доки не натиснути. */
function Price({ r, editable, own }: { r: Loose; editable: boolean; own: boolean }) {
  const { api, take, q } = useBlock('/money')
  const [price, setPrice] = useState(r.price)
  const [got, setGot] = useState<Loose>(r)
  const { run, busy, Err } = useDo(q.reload)
  const [saved, setSaved] = useState('')
  const [low, high] = useMemo(() => [Math.max(10, Math.round((r.cost * 0.8) / 10) * 10), Math.round((Math.max(r.price, r.markup?.price_for_target ?? 0) * 1.6) / 10) * 10], [r])
  useEffect(() => {
    if (price === r.price) return setGot(r)
    const t = setTimeout(() => void api.get(`/money/try?price=${price}`).then(setGot, () => {}), 250)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [price, r])
  return (
    <section className="flex flex-col gap-4">
      <H>Ціна {money(price)}</H>
      {editable && (
        <input type="range" aria-label="Ціна" aria-valuetext={money(price)} min={low} max={high} step={10} value={price} onChange={(e) => setPrice(Number(e.target.value))} className="w-full max-w-xl cursor-pointer accent-foreground" />
      )}
      <p aria-live="polite">
        Із речі лишається {money(got.left)}. {got.break_even ? `У нуль — від ${got.break_even.units} речей на місяць.` : 'У нуль не вийти.'} Націнка {decimal(got.markup.markup)}
        {got.markup.below && `, а ${own ? 'ви хочете' : 'досвід курсу радить'} ${decimal(got.markup.target)}`}.
      </p>
      {editable && <Around />}
      {editable && take && price !== r.price && (
        <Button
          variant="outline"
          className="w-fit"
          disabled={busy}
          onClick={() => run(() => api.put('/money/numbers/price', { value: price, precision: 'guess', source: 'обрали на повзунку' })).then(() => setSaved('Записано'))}
        >
          Лишити цю ціну
        </Button>
      )}
      <p role="status">{saved}</p>
      <Err />
    </section>
  )
}

const ORDER = ['slow', 'plan', 'fast'] as const

function Scenarios({ r, onlyAgain }: { r: Loose; onlyAgain: boolean }) {
  const s = r.scenarios
  return (
    <section className="flex flex-col gap-6">
      {!onlyAgain && (
        <>
          <H>{s.slow.negative_month ? `Якщо продажі підуть удвічі повільніше, гроші скінчаться на ${s.slow.negative_month}-й місяць` : 'Навіть удвічі повільніші продажі ви витримаєте'}</H>
          <Balance scenarios={s} />
        </>
      )}
      {onlyAgain && <H>Коли вистачить на другу партію</H>}
      <Table
        caption="Три варіанти року"
        head={['Якщо продажі', 'Найменший залишок', 'Друга партія', 'Вкладене повернеться']}
        rows={ORDER.map((k) => {
          const x = s[k]
          return [
            x.title,
            money(x.lowest),
            x.second_batch ? `на ${x.second_batch.month}-й місяць${x.second_batch.enough ? '' : ', але грошей не вистачить'}` : 'за рік не знадобиться',
            x.payback_month ? `на ${x.payback_month}-й місяць` : 'не за перший рік',
          ]
        })}
      />
    </section>
  )
}

/** Залишок на рахунку за місяцями. Ті самі числа є в таблиці, тож картинку читач екрана пропускає. */
function Balance({ scenarios }: { scenarios: Loose }) {
  const W = 640
  const H_ = 220
  const all = ORDER.flatMap((k) => scenarios[k].rows.map((x: Loose) => x.balance as number))
  const top = Math.max(0, ...all)
  const bottom = Math.min(0, ...all)
  const x = (m: number) => 8 + ((m - 1) / 11) * (W - 150)
  const y = (v: number) => 12 + ((top - v) / (top - bottom || 1)) * (H_ - 24)
  const dash = { slow: '2 6', plan: '', fast: '10 6' }
  const ends = ORDER.map((k) => ({ k, y: y(scenarios[k].rows.at(-1).balance) })).sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 20)
  return (
    <figure className="flex flex-col gap-2">
      <svg viewBox={`0 0 ${W} ${H_ + 24}`} aria-hidden className="w-full max-w-2xl text-foreground">
        <line x1={0} x2={W - 140} y1={y(0)} y2={y(0)} stroke="currentColor" strokeOpacity={0.4} />
        {ORDER.map((k) => (
          <polyline key={k} fill="none" stroke="currentColor" strokeWidth={2.5} strokeDasharray={dash[k]} points={scenarios[k].rows.map((r: Loose) => `${x(r.month)},${y(r.balance)}`).join(' ')} />
        ))}
        {ends.map((e) => (
          <text key={e.k} x={W - 134} y={e.y + 5} fontSize={15} fill="currentColor">
            {{ slow: 'повільно', plan: 'за планом', fast: 'швидко' }[e.k]}
          </text>
        ))}
        {[1, 6, 12].map((m) => (
          <text key={m} x={x(m)} y={H_ + 20} fontSize={15} fill="currentColor" textAnchor={m === 1 ? 'start' : 'middle'}>
            {m} міс.
          </text>
        ))}
      </svg>
      <figcaption className="text-muted-foreground">Скільки грошей лишається наприкінці кожного місяця. Лінія посередині — нуль.</figcaption>
    </figure>
  )
}

/** Якщо продасться лише половина партії. */
function Half() {
  const { q } = useBlock('/collection/samples')
  const h = q.data?.half
  if (!h) return null
  return (
    <section className="flex flex-col gap-2">
      <H>{h.result < 0 ? `Якщо продасться половина, бракуватиме ${money(h.gap)}` : 'Навіть половина партії поверне вкладене в неї'}</H>
      <Quiet>У непроданій половині лежатиме {money(h.frozen)}.</Quiet>
    </section>
  )
}

function Downloads() {
  const { api } = useBlock('/money')
  const { run, busy, Err } = useDo()
  return (
    <div className="flex flex-col gap-2">
      <Button variant="outline" className="w-fit" disabled={busy} onClick={() => run(() => api.download('/money/model.xlsx', 'model.xlsx'))}>
        Завантажити розрахунок таблицею
      </Button>
      <Quiet>Формули в ній живі: змініть число, і все перерахується.</Quiet>
      <Err />
    </div>
  )
}

/** Бізнес-план із уже вирішеного. Де бракує, так і написано. */
export function Plan() {
  const { api, q } = useBlock('/money/plan')
  const { run, busy, Err } = useDo()
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-10">
          <div className="flex flex-wrap items-center gap-4">
            <Button disabled={busy} variant="outline" onClick={() => run(() => api.download('/money/plan.docx', 'business-plan.docx'))}>
              Завантажити документ
            </Button>
            <Button disabled={busy} variant="outline" onClick={() => run(() => api.download('/money/model.xlsx', 'model.xlsx'))}>
              Завантажити розрахунок
            </Button>
            <Err />
          </div>
          {d.speech?.lines?.length > 0 && (
            <section className="flex flex-col gap-3">
              <H>Якщо є дві хвилини</H>
              {d.speech.lines.map((l: Loose) => (
                <p key={l.title}>
                  <span className="text-muted-foreground">{l.title}: </span>
                  {l.text}
                </p>
              ))}
              {d.speech.too_long && <p>За дві хвилини стільки не сказати. Скоротіть.</p>}
            </section>
          )}
          {d.sides?.length > 0 && (
            <More title="Сильне, слабке, можливості й загрози">
              <Quiet>Це видно з ваших рішень і чисел. Що з цього головне, вирішуєте ви.</Quiet>
              {d.sides.map((x: Loose) => (
                <div key={x.title}>
                  <p className="font-bold">{x.title}</p>
                  <ul className="list-disc pl-6">
                    {x.items.map((y: string) => (
                      <li key={y}>{y}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </More>
          )}
          {d.sections.map((x: Loose) => (
            <section key={x.title} className="flex flex-col gap-3">
              <H>{x.title}</H>
              {x.parts.map((p: Loose, i: number) => (
                <div key={i}>
                  <p className="font-bold">{p.title}</p>
                  {p.text && <p className="whitespace-pre-line">{p.text}</p>}
                  {p.table && <Table caption={p.title} head={p.table.head} rows={p.table.rows} />}
                  {p.ground_label && <Quiet>{p.ground_label}</Quiet>}
                </div>
              ))}
              {x.lacking.length > 0 && <Quiet>Ще бракує: {x.lacking.map((l: string | Loose) => (typeof l === 'string' ? l : l.title)).join(', ')}</Quiet>}
            </section>
          ))}
        </div>
      )}
    </Loaded>
  )
}

/** П'ять шляхів, коли грошей бракує: що дає кожен і що за це доведеться віддати. */
export function Funding({ step }: BlockProps) {
  const { q } = useBlock(`/journey/steps/${step}`)
  const rows: Loose[] = q.data?.extra?.funding ?? []
  return <Loaded q={q}>{() => <Table caption="Де взяти гроші" head={['Шлях', 'Що дає', 'Чим платите']} rows={rows.map((x) => [<b key="n">{x.name}</b>, x.gives, x.costs])} />}</Loaded>
}

/** Канали перед запуском: що лишається після комісій. */
export function ChannelsLeft() {
  const { q } = useBlock('/money')
  return (
    <Loaded q={q}>
      {(d) =>
        d.result ? (
          <div className="flex flex-col gap-4">
            <Table caption="Канали продажу" head={['Канал', 'Частка продажів', 'Лишається з речі']} rows={d.result.channels.map((c: Loose) => [c.name, `${c.share}%`, c.left > 0 ? money(c.left) : `збиток ${money(-c.left)}`])} />
            {d.wholesale && (
              <p>
                Якщо партнер забирає {d.wholesale.cut}%, з речі лишається {money(d.wholesale.left)}.
              </p>
            )}
          </div>
        ) : (
          <Soon of="channels">Спершу потрібні собівартість, ціна й канали з бізнес-плану.</Soon>
        )
      }
    </Loaded>
  )
}

/** Заявка на грант: складається з уже вирішеного, до кожного твердження є джерело. */
export function Grant() {
  const { api, q } = useBlock<Loose[]>('/money/grant')
  const { run, busy, Err } = useDo()
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-6">
          {d.map((x) => (
            <More key={x.key} title={x.title}>
              {!x.parts.length && <Quiet>Ще нічого не вирішено.</Quiet>}
              {x.parts.map((p: Loose, i: number) => (
                <div key={i}>
                  <p>{p.text}</p>
                  <Quiet>{p.source}</Quiet>
                </div>
              ))}
            </More>
          ))}
          <Button disabled={busy} variant="outline" className="w-fit" onClick={() => run(() => api.download('/money/grant.docx', 'grant.docx'))}>
            Завантажити чернетку заявки
          </Button>
          <Err />
        </div>
      )}
    </Loaded>
  )
}
