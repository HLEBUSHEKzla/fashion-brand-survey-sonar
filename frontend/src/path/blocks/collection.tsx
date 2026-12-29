import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { readImage } from '../api'
import { toNumber } from '../AnswerField'
import { MainButton, money, More, Said, SaveNote, share, useAutosave } from '../bits'
import type { BlockProps } from './kit'
import { H, Loaded, Pick, Quiet, Table, useBlock, useDo } from './kit'

const pieces = (n: number) => `${n} ${plural(n, 'річ', 'речі', 'речей')}`
const text = (v: unknown) => (v === null || v === undefined ? '' : String(v))

function Totals({ t, sum = true }: { t: Loose; sum?: boolean }) {
  if (!t.items.length) return null
  return (
    <div className="flex flex-col gap-2">
      {sum && (
        <p className="text-lg">
          {pieces(t.items.length)[0].toUpperCase() + pieces(t.items.length).slice(1)}, разом {money(t.money)}.{' '}
          {t.budget !== null && (t.over > 0 ? `Це на ${money(t.over)} більше, ніж ви заклали на партію (${money(t.budget)}).` : `На партію ви заклали ${money(t.budget)}, вміщається.`)}
        </p>
      )}
      {t.borrowed && <Quiet>Де у речі ще немає собівартості чи кількості, взято число з бізнес-плану або найменшу партію.</Quiet>}
      {t.unknown.length > 0 && <Quiet>Не порахувати: {t.unknown.join(', ')}</Quiet>}
    </div>
  )
}

/** Дошка настрою: 8–15 зображень, кожне з підписом «що саме беремо» і джерелом. */
export function Moodboard() {
  const { api, q, take } = useBlock('/collection')
  const { run, busy, Err } = useDo()
  const [file, setFile] = useState<File | null>(null)
  const [caption, setCaption] = useState('')
  const [source, setSource] = useState('')
  return (
    <Loaded q={q}>
      {(d) => {
        const b = d.board
        const put = (board: Loose) => q.setData({ ...d, board })
        const mood = b.images.filter((i: Loose) => i.kind === 'mood')
        const live = mood.filter((i: Loose) => !i.archived)
        const old = mood.filter((i: Loose) => i.archived)
        return (
          <div className="flex flex-col gap-8">
            <p className="text-lg">
              {live.length ? `На дошці ${live.length}. ` : 'Дошка порожня. '}
              {live.length < b.wanted[0] ? `Зазвичай вистачає від ${b.wanted[0]} до ${b.wanted[1]}: менше не показує настрою.` : live.length > b.wanted[1] ? `Більше за ${b.wanted[1]} розмиває настрій. Приберіть слабші.` : ''}
            </p>
            {b.sameness?.same && (
              <p>
                {share(b.sameness.share)} зображень з одного джерела: {b.sameness.top}. Так виходить чужа колекція, а не ваша.
              </p>
            )}
            <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {live.map((i: Loose) => (
                <li key={i.id} className="flex flex-col gap-2">
                  <Picture id={i.id} alt={i.caption} />
                  <p>{i.caption}</p>
                  <Quiet>{i.source}</Quiet>
                  {take && (
                    <button type="button" className="w-fit cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch(`/collection/images/${i.id}`, { archived: true }).then(put))}>
                      Прибрати з дошки
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {take && (
              <form
                className="flex max-w-xl flex-col gap-3"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (file)
                    void run(() =>
                      api.file<Loose>('/collection/images', file, { caption, source, kind: 'mood' }).then((v) => {
                        put(v)
                        setFile(null)
                        setCaption('')
                      }),
                    )
                }}
              >
                <h3 className="font-bold">Додати зображення</h3>
                <input type="file" accept="image/jpeg,image/png,image/webp" aria-label="Зображення" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                <Input aria-label="Що саме з нього беремо" placeholder="Що саме з нього беремо: колір, лінію, фактуру" value={caption} onChange={(e) => setCaption(e.target.value)} />
                <Input aria-label="Звідки воно" placeholder="Звідки воно" value={source} onChange={(e) => setSource(e.target.value)} />
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !file || !caption.trim()}>
                  Додати
                </Button>
                <Quiet>Це для вас і дизайнера. Публікувати чужі зображення без дозволу не можна.</Quiet>
              </form>
            )}
            <Err />
            {old.length > 0 && (
              <More title={`Прибрані (${old.length})`}>
                {old.map((i: Loose) => (
                  <p key={i.id}>
                    {i.caption}{' '}
                    {take && (
                      <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch(`/collection/images/${i.id}`, { archived: false }).then(put))}>
                        повернути
                      </button>
                    )}
                  </p>
                ))}
              </More>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

export function Picture({ id, alt }: { id: number; alt: string }) {
  const { id: pid } = useBlock('/collection')
  const [src, setSrc] = useState('')
  const [bad, setBad] = useState(false)
  useEffect(() => {
    let url = ''
    let gone = false
    readImage(pid, id).then(
      (u) => (gone ? URL.revokeObjectURL(u) : setSrc((url = u))),
      () => setBad(true),
    )
    return () => {
      gone = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [pid, id])
  if (bad) return <p className="text-muted-foreground">Зображення не відкрилося: {alt}</p>
  return src ? <img src={src} alt={alt} className="aspect-[4/5] w-full rounded-lg object-cover" /> : <div className="aspect-[4/5] w-full rounded-lg bg-muted" />
}

/** Перелік речей із роллю кожної. Сума рахується відразу. */
export function Items() {
  const { api, q, take } = useBlock('/collection')
  const { run, busy, Err } = useDo()
  const [name, setName] = useState('')
  const [role, setRole] = useState('base')
  return (
    <Loaded q={q}>
      {(d) => {
        const live = d.items.filter((i: Loose) => i.verdict !== 'drop')
        const sum = (id: number) => d.totals.items.find((t: Loose) => t.id === id)
        return (
          <div className="flex flex-col gap-8">
            {!live.length && <p className="text-lg">Речей ще немає. Почніть із трьох-п’яти, які не соромно залишити, якщо решта не продасться.</p>}
            <Totals t={d.totals} />
            {live.length > 0 && (
              <Table
                caption="Речі дропу"
                head={['Річ', 'Роль', 'Кількість', 'Коштуватиме']}
                rows={live.map((i: Loose) => [
                  <b key="n">{i.name}</b>,
                  take ? <Pick key="r" hideLabel label={`Роль: ${i.name}`} value={i.role} options={Object.entries(d.roles)} onChange={(v) => run(() => api.patch(`/collection/items/${i.id}`, { role: v }).then(q.setData))} /> : i.role_label,
                  sum(i.id)?.quantity ?? '—',
                  money(sum(i.id)?.money),
                ])}
              />
            )}
            {take && (
              <form
                className="flex flex-wrap items-end gap-3"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() =>
                    api.post<Loose>('/collection/items', { name, role }).then((v) => {
                      q.setData(v)
                      setName('')
                    }),
                  )
                }}
              >
                <label className="flex min-w-60 flex-1 flex-col gap-2">
                  <span className="font-bold">Нова річ</span>
                  <Input value={name} onChange={(e) => setName(e.target.value)} />
                </label>
                <div className="w-52">
                  <Pick label="Її роль" value={role} onChange={setRole} options={Object.entries(d.roles)} />
                </div>
                <Button type="submit" variant="outline" disabled={busy || !name.trim()}>
                  Додати
                </Button>
              </form>
            )}
            <Err />
            <More title="Що означають ролі">
              <ul className="list-disc pl-6">
                {Object.entries(d.role_help as Record<string, string>).map(([k, v]) => (
                  <li key={k}>
                    <b>{d.roles[k]}</b>: {v}
                  </li>
                ))}
              </ul>
            </More>
          </div>
        )
      }}
    </Loaded>
  )
}

/** Скільки коштуватиме перелік. */
export function ListCost() {
  const { q } = useBlock('/collection')
  return <Loaded q={q}>{(d) => (d.totals.items.length ? <Totals t={d.totals} /> : <Quiet>Переліку речей ще немає.</Quiet>)}</Loaded>
}

/** Яку потребу закриває кожна річ. Порожній рядок так само важливий, як заповнений. */
export function NeedMatrix() {
  const { api, q, take } = useBlock('/collection/needs')
  const { run, Err } = useDo()
  const [open, setOpen] = useState<number | null>(null)
  return (
    <Loaded q={q}>
      {(d) => {
        if (!d.items.length || !d.needs.length) return <p>{d.items.length ? 'Потреби з’являться з висновків про людей.' : 'Спершу додайте речі.'}</p>
        const link = (item: number, need: string) => d.links.find((x: Loose) => x.item_id === item && x.need === need)
        const item = d.items.find((i: Loose) => i.id === (open ?? d.items[0].id))
        return (
          <div className="flex flex-col gap-8">
            {d.nobody_covers.length > 0 && <p className="text-lg">Жодна річ не закриває: {d.nobody_covers.join('; ')}.</p>}
            {d.for_nobody.length > 0 && <p className="text-lg">Не видно, кому потрібні: {d.for_nobody.join(', ')}. Або знайдіть потребу, або напишіть, що це ваше рішення.</p>}
            <Table
              caption="Потреби і речі"
              head={['Потреба', ...d.items.map((i: Loose) => i.name)]}
              rows={d.needs.map((n: Loose) => [n.title, ...d.items.map((i: Loose) => d.strength[link(i.id, n.need)?.strength ?? 0])])}
            />
            {take && (
              <section className="flex flex-col gap-4">
                <div className="max-w-sm">
                  <Pick label="Змінити для речі" value={String(item.id)} options={d.items.map((i: Loose) => [String(i.id), i.name])} onChange={(v) => setOpen(Number(v))} />
                </div>
                {d.needs.map((n: Loose) => {
                  const x = link(item.id, n.need)
                  return (
                    <div key={n.need} className="grid gap-3 border-t border-border pt-4 md:grid-cols-[2fr_1fr_1fr]">
                      <p>{n.title}</p>
                      <Pick
                        label="Закриває"
                        value={String(x?.strength ?? 0)}
                        options={Object.entries(d.strength)}
                        onChange={(v) => run(() => api.put('/collection/needs', { item_id: item.id, need: n.need, strength: Number(v), value: x?.value ?? '' }).then(q.setData))}
                      />
                      {x && d.values.length > 0 && (
                        <Pick
                          label="Яка цінність за цим"
                          value={x.value}
                          options={[['', 'не вказано'], ...d.values.map((v: string): [string, string] => [v, v])]}
                          onChange={(v) => run(() => api.put('/collection/needs', { item_id: item.id, need: n.need, strength: x.strength, value: v }).then(q.setData))}
                        />
                      )}
                    </div>
                  )
                })}
                <Ours key={item.id} item={item} />
              </section>
            )}
            <Err />
            {d.sets.length > 0 ? (
              <section className="flex flex-col gap-4">
                <H>Набори, які вміщаються в гроші</H>
                <ol className="flex list-decimal flex-col gap-3 pl-6">
                  {d.sets.map((x: Loose, i: number) => (
                    <li key={i}>
                      {x.items.join(', ')} — {money(x.cost)}.{' '}
                      {x.uncovered.length ? `Без відповіді лишається: ${x.uncovered.join('; ')}.` : 'Закриває все, що ви позначили.'}
                    </li>
                  ))}
                </ol>
                <Quiet>Сонар перебрав усі поєднання. Він не знає, що вам подобається, тож вибирати вам.</Quiet>
              </section>
            ) : (
              <Quiet>{d.no_sets}</Quiet>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

/** Річ може існувати й без слів людей, але тоді це рішення засновників, і воно записане. */
function Ours({ item }: { item: Loose }) {
  const { api } = useBlock('/collection')
  const { state, change } = useAutosave<string>((v) => api.patch(`/collection/items/${item.id}`, { ours: v }))
  const [v, setV] = useState(item.ours)
  return (
    <label className="flex max-w-xl flex-col gap-2">
      <span className="font-bold">Якщо ніхто про таке не казав, чому вона все одно потрібна</span>
      <Textarea
        rows={2}
        value={v}
        onChange={(e) => {
          setV(e.target.value)
          change(e.target.value)
        }}
      />
      <SaveNote state={state} />
    </label>
  )
}

/** Випадкове поєднання: матеріал, річ і тема з ваших списків. */
export function Combos() {
  const { q } = useBlock('/collection/combos')
  return (
    <Loaded q={q}>
      {(d) =>
        d.empty.length ? (
          <p>Щоб поєднувати, заповніть списки: {d.empty.join(', ')}. Вони в таблиці «Списки для випадкового поєднання» на цьому ж кроці.</p>
        ) : (
          <div className="flex flex-col items-start gap-6">
            <p aria-live="polite" className="font-serif text-3xl">
              {d.mix.material} × {d.mix.item} × {d.mix.theme}
            </p>
            <MainButton onClick={() => void q.reload()}>Ще одне</MainButton>
            <Quiet>Це щоб зрушити з місця, а не готові ідеї. Усього поєднань {d.total}.</Quiet>
          </div>
        )
      }
    </Loaded>
  )
}

/** Картки речей: стільки, скільки треба конструкторові, щоб не вгадувати. */
export function ItemCards({ topic }: BlockProps) {
  const { api, q, take } = useBlock('/collection')
  const { run, busy, Err } = useDo()
  const [open, setOpen] = useState<number | null>(null)
  return (
    <Loaded q={q}>
      {(d) => {
        const live = d.items.filter((i: Loose) => i.verdict !== 'drop')
        if (!live.length) return <p>Спершу складіть перелік речей на кроці 6.</p>
        const bare = live.filter((i: Loose) => i.lacking.length)
        const i = live.find((x: Loose) => x.id === (open ?? bare[0]?.id ?? live[0].id)) ?? live[0]
        return (
          <div className="flex flex-col gap-8">
            {bare.length ? (
              <ul className="flex flex-col gap-1 text-lg">
                {bare.map((x: Loose) => (
                  <li key={x.id}>
                    {x.name}: бракує {x.lacking.join(', ')}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-lg">У картках є все, що потрібно, щоб шити.</p>
            )}
            <div className="max-w-sm">
              <Pick label="Картка" value={String(i.id)} options={live.map((x: Loose) => [String(x.id), x.name])} onChange={(v) => setOpen(Number(v))} />
            </div>
            <Card key={i.id} i={i} d={d} take={take} onSaved={q.setData} short={Boolean(topic)} />
            <div className="flex flex-col gap-2">
              <Button variant="outline" className="w-fit" disabled={busy} onClick={() => run(() => api.download('/collection/spec.docx', 'samples.docx'))}>
                Завантажити картки для майстра
              </Button>
              <Err />
            </div>
          </div>
        )
      }}
    </Loaded>
  )
}

function Card({ i, d, take, onSaved, short }: { i: Loose; d: Loose; take: boolean; onSaved: (v: Loose) => void; short: boolean }) {
  const { api } = useBlock('/collection')
  const f = d.fields
  const [card, setCard] = useState<Loose>(i.card)
  const [n, setN] = useState<Loose>(() => ({ ...Object.fromEntries(Object.keys(f.amounts).map((k) => [k, text(i.numbers[k])])), sizes: Object.entries(i.numbers.sizes ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ') }))
  const [error, setError] = useState('')
  const { state, change } = useAutosave<Loose>((v) =>
    api.patch(`/collection/items/${i.id}`, v).then(
      (x) => {
        setError('')
        onSaved(x)
      },
      (e: Error) => {
        setError(e.message)
        throw e
      },
    ),
  )
  const save = (c: Loose, m: Loose) => {
    const sizes = Object.fromEntries(
      String(m.sizes)
        .split(',')
        .map((x) => x.split(':').map((y) => y.trim()))
        .filter(([k]) => k)
        .map(([k, v]) => [k, toNumber(v ?? '') || 0]),
    )
    change({ card: c, numbers: { ...Object.fromEntries(Object.keys(f.amounts).map((k) => [k, m[k] === '' ? null : toNumber(m[k])])), sizes } })
  }
  const setText = (k: string, v: unknown) => {
    const next = { ...card, [k]: v }
    setCard(next)
    save(next, n)
  }
  const setNum = (k: string, v: string) => {
    const next = { ...n, [k]: v }
    setN(next)
    save(card, next)
  }
  const s = d.sizes
  return (
    <fieldset disabled={!take} className="flex flex-col gap-6">
      <legend className="sr-only">{i.name}</legend>
      <div className="grid gap-6 md:grid-cols-2">
        {Object.entries(f.texts as Record<string, [string, string]>)
          .filter(([k]) => !short || ['about', 'fit', 'mood', 'details', 'material'].includes(k))
          .map(([k, [title, hint]]) => (
            <label key={k} className="flex flex-col gap-2">
              <span className="font-bold">{title}</span>
              <Textarea rows={2} className="field-sizing-content" value={text(card[k])} onChange={(e) => setText(k, e.target.value)} />
              <span className="text-muted-foreground">{hint}</span>
            </label>
          ))}
      </div>
      <div className="grid gap-6 md:grid-cols-3">
        {Object.entries(f.choices as Record<string, [string, Record<string, string>]>).map(([k, [title, opts]]) => (
          <Pick key={k} label={title} value={text(card[k])} options={[['', 'не вказано'], ...Object.entries(opts)]} onChange={(v) => setText(k, v)} />
        ))}
      </div>
      {!short && (
        <>
          <div className="flex flex-wrap gap-6">
            {Object.entries(f.ticks as Record<string, string>).map(([k, title]) => (
              <label key={k} className="flex cursor-pointer items-center gap-3">
                <input type="checkbox" className="size-5 accent-foreground" checked={Boolean(card[k])} onChange={(e) => setText(k, e.target.checked)} />
                {title}
              </label>
            ))}
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            {Object.entries(f.amounts as Record<string, string>).map(([k, title]) => (
              <label key={k} className="flex flex-col gap-2">
                <span className="font-bold">{title}</span>
                <Input inputMode="decimal" value={n[k]} onChange={(e) => setNum(k, e.target.value)} />
              </label>
            ))}
          </div>
        </>
      )}
      <label className="flex max-w-xl flex-col gap-2">
        <span className="font-bold">Розміри і скільки кожного</span>
        <Input placeholder="S: 5, M: 10, L: 5" value={n.sizes} onChange={(e) => setNum('sizes', e.target.value)} />
        {s.people > 0 && (
          <span className="text-muted-foreground">
            Розмір назвали {s.people} {plural(s.people, 'людина', 'людини', 'людей')}. З поправкою на звичну сітку: {Object.entries(s.shares as Record<string, number>).map(([k, v]) => `${k} ${share(v)}`).join(', ')}
          </span>
        )}
      </label>
      {error ? <p role="alert">{error}</p> : <SaveNote state={state} />}
      <Why id={i.id} />
    </fieldset>
  )
}

/** «Чому вона існує»: від слів людей до речі й назад до продажу. */
function Why({ id }: { id: number }) {
  const { q } = useBlock(`/collection/items/${id}/why`)
  const d = q.data
  if (!d) return null
  return (
    <More title="Чому вона існує">
      {!d.from_people && <p>{d.ours ? `Це ваше рішення: ${d.ours}` : 'Люди про таку потребу не говорили, і причину ви ще не записали.'}</p>}
      <ol className="flex flex-col gap-3">
        {d.chain.map((x: Loose) => (
          <li key={x.name}>
            <span className="text-muted-foreground">{x.name}: </span>
            {x.missing ? <span className="text-muted-foreground">тут нитка обривається</span> : x.text}
            {x.quotes.map((y: Loose, k: number) => (
              <Said key={k} quote={y.quote} who={y.who} />
            ))}
          </li>
        ))}
      </ol>
    </More>
  )
}

/** Скільки шити: за тим, що дорожче — недошити чи перешити. */
export function Quantity() {
  const { api, q } = useBlock('/collection')
  const [item, setItem] = useState('')
  const [expect, setExpect] = useState('')
  const [spread, setSpread] = useState('')
  const [left, setLeft] = useState('')
  const [got, setGot] = useState<Loose | null>(null)
  const { run, busy, Err } = useDo()
  return (
    <Loaded q={q}>
      {(d) => {
        const live = d.items.filter((i: Loose) => i.verdict !== 'drop')
        if (!live.length) return <p>Спершу потрібні речі.</p>
        const id = item || String(live[0].id)
        return (
          <div className="flex flex-col gap-6">
            <Totals t={d.totals} />
            <Table caption="Кольори, розміри, кількість" head={['Річ', 'Кольорів', 'Кількість', 'Розміри']} rows={live.map((i: Loose) => [i.name, text(i.numbers.colors) || '—', text(i.numbers.quantity) || '—', Object.entries(i.numbers.sizes ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ') || '—'])} />
            {d.min_batch && <Quiet>Найменша партія, яку вам назвали: {d.min_batch}.</Quiet>}
            <More title="Порахувати, скільки шити">
              <form
                className="flex max-w-xl flex-col gap-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() => api.get(`/collection/items/${id}/quantity?expect=${toNumber(expect)}&spread=${toNumber(spread)}&leftover=${toNumber(left) || 0}`).then(setGot))
                }}
              >
                <Pick label="Річ" value={id} options={live.map((i: Loose) => [String(i.id), i.name])} onChange={setItem} />
                <label className="flex flex-col gap-2">
                  Скільки, на вашу думку, продасться за сезон
                  <Input className="w-40" inputMode="numeric" value={expect} onChange={(e) => setExpect(e.target.value)} />
                </label>
                <label className="flex flex-col gap-2">
                  На скільки ви можете помилитися в кожен бік
                  <Input className="w-40" inputMode="numeric" value={spread} onChange={(e) => setSpread(e.target.value)} />
                </label>
                <label className="flex flex-col gap-2">
                  За скільки грн віддасте непродану
                  <Input className="w-40" inputMode="decimal" value={left} onChange={(e) => setLeft(e.target.value)} />
                </label>
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !expect || !spread}>
                  Порахувати
                </Button>
                <Err />
                {got && (
                  <p role="status">
                    {got.units === null ? 'За таких чисел шити невигідно: кожна річ дає збиток.' : `Близько ${got.units}. `}
                    {got.units !== null && `Недошити одну — втратити ${money(got.lose_short)}, перешити одну — ${money(got.lose_extra)}. `}
                    {got.units !== null && got.min_batch > got.units && `Менше за ${got.min_batch} вам не пошиють, тож ризик тут більший.`}
                  </p>
                )}
              </form>
            </More>
          </div>
        )
      }}
    </Loaded>
  )
}

/** Матриця дропу: речі за ролями в одному вікні. */
export function Matrix() {
  const { api, q, take } = useBlock('/collection')
  const { run, busy, Err } = useDo()
  return (
    <Loaded q={q}>
      {(d) => {
        const live = d.items.filter((i: Loose) => i.verdict !== 'drop')
        if (!live.length) return <p>Матриця складеться з переліку речей.</p>
        const sum = (id: number) => d.totals.items.find((t: Loose) => t.id === id) ?? {}
        const one = Object.keys(d.roles).filter((r) => !live.some((i: Loose) => i.role === r))
        return (
          <div className="flex flex-col gap-8">
            <Totals t={d.totals} />
            {one.includes('base') && <p>Немає жодної основи: речі, яку купуватимуть щодня.</p>}
            <Table
              caption="Матриця"
              head={['Річ', 'Роль', 'Колір', 'Кількість', 'Собівартість', 'Ціна', 'Разом']}
              rows={live.map((i: Loose) => {
                const t = sum(i.id)
                return [i.name, i.role_label, text(i.card.color) || '—', t.quantity ?? '—', money(t.cost), money(t.price), money(t.money)]
              })}
            />
            <div className="flex flex-col gap-2">
              <Button variant="outline" className="w-fit" disabled={busy} onClick={() => run(() => api.download('/collection/matrix.xlsx', 'matrix.xlsx'))}>
                Завантажити таблицею
              </Button>
              <Err />
            </div>
            {take && <Quiet>Числа змінюються в картках речей.</Quiet>}
          </div>
        )
      }}
    </Loaded>
  )
}

const JUDGE: [string, string][] = [
  ['', 'ще не робили'],
  ['yes', 'пройдено'],
  ['no', 'не пройдено'],
]

/** Критерії записують до зразків. Після результату межу видно як змінену. */
export function Tests() {
  const { api, q, take } = useBlock('/collection/samples')
  const all = useBlock('/collection')
  const { run, busy, Err } = useDo()
  const names: Record<number, string> = Object.fromEntries((all.q.data?.items ?? []).map((i: Loose) => [i.id, i.name]))
  const put = (samples: unknown) => q.setData({ ...q.data, samples })
  return (
    <Loaded q={q}>
      {(d) => {
        if (!d.samples.length) return <p>Спершу потрібні речі.</p>
        const bare = d.samples.filter((x: Loose) => !x.tests.length)
        return (
          <div className="flex flex-col gap-8">
            <p className="text-lg">{bare.length ? `Ще не домовилися, що вважати добрим: ${bare.map((x: Loose) => names[x.id]).join(', ')}.` : 'Межі записано для кожної речі. Добре, що до зразків.'}</p>
            {d.samples.map((x: Loose) => (
              <section key={x.id} className="flex flex-col gap-4 border-t-2 border-foreground pt-4">
                <H>{names[x.id]}</H>
                {x.tests.map((t: Loose) => (
                  <Test key={t.id} t={t} take={take} run={run} put={put} />
                ))}
                {take && (
                  <div className="flex flex-wrap items-start gap-6">
                    {!x.tests.length && (
                      <Button variant="outline" size="sm" disabled={busy} onClick={() => run(() => api.post(`/collection/items/${x.id}/tests/usual`).then(put))}>
                        Взяти звичні перевірки
                      </Button>
                    )}
                    <NewTest onAdd={(b) => run(() => api.post(`/collection/items/${x.id}/tests`, b).then(put))} />
                  </div>
                )}
              </section>
            ))}
            <Err />
          </div>
        )
      }}
    </Loaded>
  )
}

function NewTest({ onAdd }: { onAdd: (b: Loose) => void }) {
  const [name, setName] = useState('')
  const [threshold, setThreshold] = useState('')
  const [must, setMust] = useState(false)
  return (
    <More title="Додати свою">
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          onAdd({ name, threshold, must })
          setName('')
          setThreshold('')
        }}
      >
        <Input aria-label="Що перевіряємо" placeholder="Що перевіряємо" value={name} onChange={(e) => setName(e.target.value)} />
        <Input aria-label="Який результат добрий" placeholder="Який результат добрий" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
        <label className="flex cursor-pointer items-center gap-3">
          <input type="checkbox" className="size-5 accent-foreground" checked={must} onChange={(e) => setMust(e.target.checked)} />
          Без цього в партію не йде
        </label>
        <Button type="submit" size="sm" variant="outline" className="w-fit" disabled={!name.trim()}>
          Додати
        </Button>
      </form>
    </More>
  )
}

function Test({ t, take, run, put }: { t: Loose; take: boolean; run: (p: () => Promise<unknown>) => Promise<unknown>; put: (v: unknown) => void }) {
  const { api } = useBlock('/collection')
  const [result, setResult] = useState(t.result ?? '')
  const [threshold, setThreshold] = useState(t.threshold)
  const [why, setWhy] = useState('')
  const known = t.passed !== null || Boolean(t.result)
  const judge = t.passed === null ? '' : t.passed ? 'yes' : 'no'
  const send = (v: string) => run(() => api.put(`/collection/tests/${t.id}/result`, { result, passed: v === '' ? null : v === 'yes' }).then(put))
  return (
    <div className="flex flex-col gap-3 border-t border-border pt-4">
      <p>
        <b>{t.name}</b> — {t.threshold || 'межі немає'}
        {t.must && ' · обов’язково'}
      </p>
      {t.changed && (
        <Quiet>
          Межу змінили після результату{t.changed.was ? `, була «${t.changed.was}»` : ''}
          {t.changed.why ? `. Чому: ${t.changed.why}` : ''}
        </Quiet>
      )}
      {take && (
        <div className="grid items-end gap-3 md:grid-cols-[2fr_1fr]">
          <label className="flex flex-col gap-2">
            Що вийшло
            <Input value={result} onChange={(e) => setResult(e.target.value)} onBlur={() => result !== (t.result ?? '') && void send(judge)} />
          </label>
          <Pick label="Підсумок" value={judge} options={JUDGE} onChange={send} />
        </div>
      )}
      {take && (
        <More title="Змінити межу">
          <Input aria-label="Нова межа" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
          {known && <Input aria-label="Чому змінюєте" placeholder="Чому змінюєте, коли результат уже відомий" value={why} onChange={(e) => setWhy(e.target.value)} />}
          <div className="flex gap-3">
            <Button size="sm" variant="outline" disabled={!threshold.trim() || threshold === t.threshold} onClick={() => run(() => api.put(`/collection/tests/${t.id}/threshold`, { threshold, why }).then(put))}>
              Записати
            </Button>
            {!known && (
              <Button size="sm" variant="ghost" onClick={() => run(() => api.del(`/collection/tests/${t.id}`).then(put))}>
                Прибрати перевірку
              </Button>
            )}
          </div>
        </More>
      )}
    </div>
  )
}

/** Зразки поруч: перевірки, люди, гроші, голоси. Рішення про кожен окреме. */
export function Samples({ topic }: BlockProps) {
  const { api, q, take } = useBlock('/collection/samples')
  const all = useBlock('/collection')
  const { run, Err } = useDo(() => Promise.all([q.reload(), all.q.reload()]))
  return (
    <Loaded q={q}>
      {(d) => (
        <Loaded q={all.q}>
          {(c) => {
            if (!d.samples.length) return <p>Зразки з’являться з переліку речей.</p>
            return (
              <div className="flex flex-col gap-10">
                {d.samples.map((x: Loose) => {
                  const i = c.items.find((y: Loose) => y.id === x.id)
                  return i ? <Sample key={x.id} x={x} i={i} d={d} c={c} take={take} run={run} api={api} deciding={Boolean(topic)} /> : null
                })}
                <Err />
                {d.half && (
                  <p>
                    {d.half.result < 0 ? `Якщо з цих речей продасться половина, бракуватиме ${money(d.half.gap)}.` : 'Навіть якщо продасться половина, вкладене в партію повернеться.'}
                  </p>
                )}
              </div>
            )
          }}
        </Loaded>
      )}
    </Loaded>
  )
}

function Sample({ x, i, d, c, take, run, api, deciding }: { x: Loose; i: Loose; d: Loose; c: Loose; take: boolean; run: (p: () => Promise<unknown>) => Promise<unknown>; api: ReturnType<typeof useBlock>['api']; deciding: boolean }) {
  const [verdict, setVerdict] = useState(i.verdict)
  const [reason, setReason] = useState('')
  const failed = x.tests.filter((t: Loose) => t.passed === false)
  const undone = x.tests.filter((t: Loose) => t.passed === null)
  const r = x.demand_result
  return (
    <article className="flex flex-col gap-4 border-t-2 border-foreground pt-4">
      <h2 className="font-serif text-2xl">
        {i.name}
        {i.verdict_label && <span className="text-muted-foreground"> — {i.verdict_label}</span>}
      </h2>
      <ul className="flex flex-col gap-1">
        <li>
          {x.tests.length ? (failed.length ? `Не пройшла: ${failed.map((t: Loose) => t.name).join(', ')}. ` : 'Провалених перевірок немає. ') : 'Перевірок не записано. '}
          {undone.length > 0 && `Ще не робили: ${undone.map((t: Loose) => t.name).join(', ')}.`}
        </li>
        <li>
          {i.worn.length ? `Носили: ${i.worn.length}, із них незнайомих ${x.worn_strangers}.` : 'Ніхто ще не носив.'}
          {i.rounds.length > 0 && ` Кіл доопрацювання ${i.rounds.length}, витрачено ${money(x.spent)}.`}
        </li>
        {r && (
          <li>
            Замовили {i.demand.orders ?? 0} з {i.demand.seen}: {r.label}.{r.outcome === 'few' && ` Щоб зрозуміти, треба показати щонайменше ${r.need}.`}
          </li>
        )}
        {x.votes && (
          <li>
            За партію {x.votes.yes}, проти {x.votes.no}.
          </li>
        )}
      </ul>
      {x.votes?.why.some((w: Loose) => w.vote !== 'yes') && (
        <More title="Чому хтось проти">
          {x.votes.why.filter((w: Loose) => w.vote !== 'yes').map((w: Loose, k: number) => (
            <p key={k}>{w.text}</p>
          ))}
        </More>
      )}
      {x.small_batch && <p>Думки розійшлися. Можна пошити найменшу партію. {x.small_batch}</p>}
      {x.check_worth && <Quiet>Ще одна перевірка варта щонайбільше {money(x.check_worth)}. Якщо вона дорожча, вирішуйте зараз.</Quiet>}
      {take && !deciding && (
        <>
          <Demand i={i} d={d} onSave={(b) => run(() => api.put(`/collection/items/${i.id}/demand`, b))} />
          <Worn i={i} onAdd={(b) => run(() => api.post(`/collection/items/${i.id}/worn`, b))} onCut={(at) => run(() => api.del(`/collection/items/${i.id}/worn/${at}`))} />
          <Rounds i={i} onAdd={(b) => run(() => api.post(`/collection/items/${i.id}/rounds`, b))} onCut={(at) => run(() => api.del(`/collection/items/${i.id}/rounds/${at}`))} />
        </>
      )}
      {take && (
        <form
          className="grid items-end gap-3 md:grid-cols-[1fr_2fr_auto]"
          onSubmit={(e) => {
            e.preventDefault()
            void run(() => api.put(`/collection/items/${i.id}/verdict`, { verdict, reason }))
          }}
        >
          <Pick label="Що з нею робимо" value={verdict} options={[['', 'ще не вирішили'], ...Object.entries(c.verdicts as Record<string, string>)]} onChange={setVerdict} />
          <label className="flex flex-col gap-2">
            <span className="font-bold">Чому</span>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <Button type="submit" variant="outline" disabled={verdict === i.verdict && !reason}>
            Записати
          </Button>
        </form>
      )}
    </article>
  )
}

function Demand({ i, d, onSave }: { i: Loose; d: Loose; onSave: (b: Loose) => void }) {
  const had = i.demand ?? {}
  const [f, setF] = useState<Record<string, string>>(() => ({ shown: text(had.shown), how: text(had.how), ...Object.fromEntries(Object.keys(d.saw).map((k) => [k, text(had[k])])), p0: had.p0 ? String(had.p0 * 100) : '', p1: had.p1 ? String(had.p1 * 100) : '' }))
  const set = (k: string, v: string) => setF({ ...f, [k]: v })
  return (
    <More title="Показати людям і порахувати замовлення">
      <form
        className="flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault()
          const num = (v: string, by = 1) => (v === '' ? null : toNumber(v) / by)
          onSave({ shown: f.shown, how: f.how, ...Object.fromEntries(Object.keys(d.saw).map((k) => [k, num(f[k])])), p0: num(f.p0, 100), p1: num(f.p1, 100) })
        }}
      >
        <Quiet>Межі запишіть до показу. Вподобання нічого не кажуть про гроші, тому рахуємо лише замовлення.</Quiet>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-2">
            Провал, якщо замовили менше, %
            <Input inputMode="decimal" value={f.p0} onChange={(e) => set('p0', e.target.value)} />
          </label>
          <label className="flex flex-col gap-2">
            Успіх, якщо замовили від, %
            <Input inputMode="decimal" value={f.p1} onChange={(e) => set('p1', e.target.value)} />
          </label>
          <label className="flex flex-col gap-2">
            Де й кому показали
            <Input value={f.shown} onChange={(e) => set('shown', e.target.value)} />
          </label>
          <Pick label="Як показували" value={f.how} options={[['', 'не вказано'], ...Object.entries(d.how as Record<string, string>)]} onChange={(v) => set('how', v)} />
          {Object.entries(d.saw as Record<string, string>).map(([k, title]) => (
            <label key={k} className="flex flex-col gap-2">
              {title}
              <Input inputMode="numeric" value={f[k]} onChange={(e) => set(k, e.target.value)} />
            </label>
          ))}
        </div>
        {(had.late || had.changed) && <p>Межі записані після показу, тож цей результат нічого не доводить.</p>}
        <Button type="submit" variant="outline" className="w-fit">
          Записати
        </Button>
      </form>
    </More>
  )
}

function Worn({ i, onAdd, onCut }: { i: Loose; onAdd: (b: Loose) => void; onCut: (at: number) => void }) {
  const [f, setF] = useState({ who: '', audience: 'strangers', days: '', note: '' })
  return (
    <More title="Хто носив і що сказав">
      <ul className="flex flex-col gap-2">
        {i.worn.map((w: Loose, k: number) => (
          <li key={k}>
            {w.who || 'без імені'}, {w.audience === 'own' ? 'з наших' : 'незнайома людина'}
            {w.days ? `, днів: ${w.days}` : ''}. {w.note}{' '}
            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => onCut(k)}>
              прибрати
            </button>
          </li>
        ))}
      </ul>
      <form
        className="grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault()
          onAdd({ ...f, days: f.days ? toNumber(f.days) : null })
          setF({ ...f, who: '', days: '', note: '' })
        }}
      >
        <Input aria-label="Хто носив, без прізвища" placeholder="Хто, без прізвища" value={f.who} onChange={(e) => setF({ ...f, who: e.target.value })} />
        <Pick hideLabel label="Чи знала вас ця людина" value={f.audience} options={[['strangers', 'незнайома людина'], ['own', 'з наших']]} onChange={(audience) => setF({ ...f, audience })} />
        <Input aria-label="Скільки днів" placeholder="Скільки днів" inputMode="numeric" value={f.days} onChange={(e) => setF({ ...f, days: e.target.value })} />
        <Input aria-label="Що сказала" placeholder="Що сказала" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} />
        <Button type="submit" size="sm" variant="outline" className="w-fit">
          Додати
        </Button>
      </form>
    </More>
  )
}

function Rounds({ i, onAdd, onCut }: { i: Loose; onAdd: (b: Loose) => void; onCut: (at: number) => void }) {
  const [what, setWhat] = useState('')
  const [spent, setSpent] = useState('')
  return (
    <More title="Кола доопрацювання">
      <ol className="flex list-decimal flex-col gap-2 pl-6">
        {i.rounds.map((r: Loose, k: number) => (
          <li key={k}>
            {r.what}, {money(r.spent)}{' '}
            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => onCut(k)}>
              прибрати
            </button>
          </li>
        ))}
      </ol>
      <form
        className="grid gap-3 sm:grid-cols-[2fr_1fr_auto]"
        onSubmit={(e) => {
          e.preventDefault()
          onAdd({ what, spent: spent ? toNumber(spent) : null })
          setWhat('')
          setSpent('')
        }}
      >
        <Input aria-label="Що змінювали" placeholder="Що змінювали" value={what} onChange={(e) => setWhat(e.target.value)} />
        <Input aria-label="Скільки коштувало, грн" placeholder="Скільки, грн" inputMode="decimal" value={spent} onChange={(e) => setSpent(e.target.value)} />
        <Button type="submit" size="sm" variant="outline" disabled={!what.trim()}>
          Додати
        </Button>
      </form>
    </More>
  )
}
