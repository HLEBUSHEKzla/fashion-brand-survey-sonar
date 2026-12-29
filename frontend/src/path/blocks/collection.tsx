import type { ReactNode } from 'react'
import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { Loose } from '@/lib/utils'
import { cn, plural } from '@/lib/utils'
import { readImage } from '../api'
import { toNumber } from '../AnswerField'
import { decimal, MainButton, money, More, Said, SaveNote, share, useAutosave } from '../bits'
import { TRUST } from '../links'
import { SheetEditor } from '../SheetEditor'
import type { BlockProps } from './kit'
import { H, Loaded, Pick, Quiet, Table, useBlock, useDo } from './kit'
import { Discount } from './money'
import { Soon } from './soon'

const pieces = (n: number) => `${n} ${plural(n, 'річ', 'речі', 'речей')}`
/** Про що питають на зустрічі: по темі видно лише її запитання. */
const ASKED: Record<string, string[]> = { 't7.1': ['about', 'fit', 'mood', 'details'], 't7.2': ['material', 'season', 'wear', 'wash', 'shape', 'material_from', 'mockup'] }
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
              <More fold title={`Прибрані (${old.length})`}>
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
  const why = useWhy()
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
              <Grid
                caption="Речі дропу"
                items={live}
                cols={[]}
                take={take}
                onSaved={q.setData}
                name={why.name}
                more={[
                  [
                    'Роль',
                    (i) =>
                      take ? (
                        <div className="relative w-44">
                          <Pick hideLabel label={`Роль: ${i.name}`} value={i.role} options={Object.entries(d.roles)} onChange={(v) => run(() => api.patch(`/collection/items/${i.id}`, { role: v }).then(q.setData))} />
                        </div>
                      ) : (
                        i.role_label
                      ),
                  ],
                  [
                    'Колір',
                    (i) => (
                      <label className="flex cursor-pointer items-center gap-3">
                        <input type="checkbox" className="size-5 shrink-0 accent-foreground" disabled={!take} checked={Boolean(i.card.trend_color)} aria-label={`${i.name}: трендовий колір`} onChange={(e) => run(() => api.patch(`/collection/items/${i.id}`, { card: { trend_color: e.target.checked } }).then(q.setData))} />
                        трендовий
                      </label>
                    ),
                  ],
                  ['Кількість', (i) => sum(i.id)?.quantity ?? '—'],
                  ['Коштуватиме', (i) => money(sum(i.id)?.money)],
                ]}
              />
            )}
            {why.panel}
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
            {d.ideas.length > 0 && (
              <More title={`Ідеї, які ви записали раніше: ${d.ideas.length}`}>
                <ul className="flex flex-col gap-4">
                  {d.ideas.map((x: Loose) => (
                    <li key={x.title} className="flex flex-col items-start gap-1">
                      <b>{x.title}</b>
                      {x.about && <p>{x.about}</p>}
                      {take && (
                        <button type="button" className="min-h-11 cursor-pointer underline underline-offset-4" disabled={busy} onClick={() => run(() => api.post<Loose>('/collection/items', { name: x.title, role: 'trial', about: x.about }).then(q.setData))}>
                          Додати до речей як пробу
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </More>
            )}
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
        if (!d.items.length || !d.needs.length) return <Soon of="need_matrix">{d.items.length ? 'Потреби з’являться з висновків про людей.' : 'Спершу додайте речі.'}</Soon>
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
                <Why key={`w${item.id}`} id={item.id} name={item.name} />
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
        if (!live.length) return (
            <Soon of="item_cards" what={Object.values(d.fields.texts as Record<string, [string, string]>).map(([title]) => title)}>
              Картку має кожна річ, тож спершу складіть перелік речей на кроці 6.
            </Soon>
          )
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
            <Card key={i.id} i={i} d={d} take={take} onSaved={q.setData} topic={topic?.id} />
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

function Card({ i, d, take, onSaved, topic }: { i: Loose; d: Loose; take: boolean; onSaved: (v: Loose) => void; topic?: string }) {
  const { api } = useBlock('/collection')
  const f = d.fields
  const asked = topic ? ASKED[topic] : undefined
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
        .map(([k, v]) => [k, v ?? '']),
    )
    // числа йдуть як набрані: сервер сам скаже, яке з них не число
    change({ card: c, numbers: { ...Object.fromEntries(Object.keys(f.amounts).map((k) => [k, m[k]])), sizes } })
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
          .filter(([k]) => !asked || asked.includes(k))
          .map(([k, [title, hint]]) => (
            <label key={k} className="flex flex-col gap-2">
              <span className="font-bold">{title}</span>
              <Textarea rows={2} className="field-sizing-content" value={text(card[k])} onChange={(e) => setText(k, e.target.value)} />
              <span className="text-muted-foreground">{hint}</span>
            </label>
          ))}
      </div>
      <div className="grid gap-6 md:grid-cols-3">
        {Object.entries(f.choices as Record<string, [string, Record<string, string>]>)
          .filter(([k]) => !asked || asked.includes(k))
          .map(([k, [title, opts]]) => (
          <Pick key={k} label={title} value={text(card[k])} options={[['', 'не вказано'], ...Object.entries(opts)]} onChange={(v) => setText(k, v)} />
        ))}
      </div>
      {!asked && (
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
      {(!asked || asked.includes('sizes')) && <label className="flex max-w-xl flex-col gap-2">
        <span className="font-bold">Розміри і скільки кожного</span>
        <Input placeholder="S: 5, M: 10, L: 5" value={n.sizes} onChange={(e) => setNum('sizes', e.target.value)} />
        {s.people > 0 && (
          <span className="text-muted-foreground">
            Розмір назвали {s.people} {plural(s.people, 'людина', 'людини', 'людей')}. З поправкою на звичну сітку: {Object.entries(s.shares as Record<string, number>).map(([k, v]) => `${k} ${share(v)}`).join(', ')}
          </span>
        )}
      </label>}
      {error ? <p role="alert">{error}</p> : <SaveNote state={state} />}
      {topic !== 't7.2' && <Sketches i={i} images={d.board.images} take={take} onBoard={(board) => onSaved({ ...d, board })} />}
      <Why id={i.id} name={i.name} />
    </fieldset>
  )
}

/** Начерки речі. Вони йдуть майстрові в тому самому документі, що й картка. */
function Sketches({ i, images, take, onBoard }: { i: Loose; images: Loose[]; take: boolean; onBoard: (v: Loose) => void }) {
  const { api } = useBlock('/collection')
  const { run, busy, Err } = useDo()
  const [caption, setCaption] = useState('')
  const mine = images.filter((x) => x.kind === 'sketch' && x.item_id === i.id && !x.archived)
  return (
    <section className="flex flex-col gap-4">
      <h3 className="font-bold">Начерк</h3>
      {mine.length > 0 && (
        <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {mine.map((x) => (
            <li key={x.id} className="flex flex-col gap-2">
              <Picture id={x.id} alt={x.caption || `Начерк: ${i.name}`} />
              {x.caption && <p>{x.caption}</p>}
              {take && (
                <button type="button" className="w-fit cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch<Loose>(`/collection/images/${x.id}`, { archived: true }).then(onBoard))}>
                  Прибрати начерк
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {take && (
        <div className="flex max-w-xl flex-col gap-3">
          <Input aria-label="Що на начерку" placeholder="Що на начерку: вид ззаду, застібка" value={caption} onChange={(e) => setCaption(e.target.value)} />
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label={`Додати начерк: ${i.name}`}
            disabled={busy}
            onChange={(e) => {
              const input = e.target
              const file = input.files?.[0]
              if (!file) return
              void run(() =>
                api.file<Loose>('/collection/images', file, { caption, kind: 'sketch', item_id: String(i.id) }).then((v) => {
                  input.value = ''
                  setCaption('')
                  onBoard(v)
                }),
              )
            }}
          />
          <Quiet>Фото аркуша теж годиться. Майстер побачить начерк у картці.</Quiet>
        </div>
      )}
      <Err />
    </section>
  )
}

/** «Чому вона існує» розгортається біля речі. Дані беремо, лише коли про них спитали. */
function Why({ id, name }: { id: number; name: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="flex flex-col gap-4">
      <WhyButton name={name} open={open} onClick={() => setOpen(!open)} />
      {open && <Chain id={id} />}
    </div>
  )
}

const WhyButton = ({ name, open, onClick }: { name: string; open: boolean; onClick: () => void }) => (
  <button type="button" aria-expanded={open} aria-label={`Чому вона існує: ${name}`} onClick={onClick} className="w-fit cursor-pointer text-left underline underline-offset-4">
    Чому вона існує
  </button>
)

/** Те саме для таблиць: посилання під назвою, а відповідь під таблицею, бо в клітинці їй тісно. */
export function useWhy() {
  const [open, setOpen] = useState<Loose | null>(null)
  return {
    name: (i: Loose) => (
      <div key="n" className="flex min-w-36 flex-col gap-1">
        <b>{i.name}</b>
        <WhyButton name={i.name} open={open?.id === i.id} onClick={() => setOpen(open?.id === i.id ? null : i)} />
      </div>
    ),
    panel: open && (
      <section key={open.id} aria-live="polite" className="flex flex-col gap-4 border-l-2 border-foreground pl-6">
        <H>Чому існує «{open.name}»</H>
        <Chain id={open.id} />
      </section>
    ),
  }
}

/** Від слів людей до речі й далі до продажу. Де слів немає, там рішення команди, і це видно. */
function Chain({ id }: { id: number }) {
  const { q } = useBlock(`/collection/items/${id}/why`)
  return (
    <Loaded q={q}>
      {(d) => {
        const need = d.chain.find((x: Loose) => x.name === 'Потреба')
        const guess = !d.from_people || !need?.level || need.level < 2
        return (
          <div className="flex flex-col gap-4">
            {!d.from_people && <p>Наше рішення{d.ours ? `: ${d.ours}` : '. Чому саме так, ще не записано'}</p>}
            {guess && d.stake.money && (
              <p>
                На здогаді стоїть {money(d.stake.money)}: {d.stake.quantity} шт. по {money(d.stake.cost)}.
              </p>
            )}
            <ol className="flex flex-col gap-3">
              {d.chain.map((x: Loose) => (
                <li key={x.name} className="flex flex-col gap-2">
                  <p>
                    <span className="text-muted-foreground">{x.name}: </span>
                    {x.missing ? <span className="text-muted-foreground">{x.name === 'Потреба' ? 'слів людей тут немає, це наше рішення' : 'ще не записано'}</span> : x.text}
                  </p>
                  {x.people > 0 && (
                    <Quiet>
                      {x.people} {plural(x.people, 'людина', 'людини', 'людей')}, {TRUST[x.level]}
                    </Quiet>
                  )}
                  {x.quotes.map((y: Loose, k: number) => (
                    <Said key={k} quote={y.quote} who={y.who} />
                  ))}
                  {x.against?.length > 0 && (
                    <>
                      <p>А хтось каже інакше:</p>
                      {x.against.map((y: Loose, k: number) => (
                        <Said key={k} quote={y.quote} who={y.who} />
                      ))}
                    </>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )
      }}
    </Loaded>
  )
}

/** Числа речей правляться просто в таблиці й зберігаються під час набору. На телефоні рядок стає карткою. */
function Grid({ caption, items, cols, take, onSaved, name, more }: { caption: string; items: Loose[]; cols: [string, string][]; take: boolean; onSaved: (v: Loose) => void; name: (i: Loose) => ReactNode; more: [string, (i: Loose) => ReactNode][] }) {
  const head = 'border-b-2 border-foreground py-2 pr-4 align-bottom font-bold'
  return (
    <div className="md:overflow-x-auto" role="group" aria-label={caption}>
      <table className="block w-full border-collapse text-left text-base md:table">
        <caption className="sr-only">{caption}</caption>
        <thead className="hidden md:table-header-group">
          <tr>
            {['Річ', ...cols.map(([, t]) => t), ...more.map(([t]) => t)].map((t) => (
              <th key={t} scope="col" className={head}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="block md:table-row-group">
          {items.map((i) => (
            <GridRow key={i.id} i={i} cols={cols} take={take} onSaved={onSaved} name={name(i)} more={more} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

function GridRow({ i, cols, take, onSaved, name, more }: { i: Loose; cols: [string, string][]; take: boolean; onSaved: (v: Loose) => void; name: ReactNode; more: [string, (i: Loose) => ReactNode][] }) {
  const { api } = useBlock('/collection')
  // є справжня собівартість — правимо її, бо саме з нею тепер рахуємо
  const [real] = useState(Boolean(i.numbers.cost_real))
  const key = (k: string) => (k === 'cost' && real ? 'cost_real' : k)
  const [n, setN] = useState<Record<string, string>>(() => Object.fromEntries(cols.map(([k]) => [key(k), text(i.numbers[key(k)])])))
  const [error, setError] = useState('')
  const { state, change } = useAutosave<Record<string, string>>((numbers) =>
    api.patch(`/collection/items/${i.id}`, { numbers }).then(
      (v) => {
        setError('')
        onSaved(v)
      },
      (e: Error) => {
        setError(e.message)
        throw e
      },
    ),
  )
  const cell = 'flex items-center justify-between gap-4 py-2 align-top md:table-cell md:border-b md:border-border md:py-3 md:pr-4'
  const label = (t: string) => <span className="text-muted-foreground md:hidden">{t}</span>
  return (
    <tr className="block border-t-2 border-foreground py-4 md:table-row md:border-0">
      <th scope="row" className="block py-2 align-top font-normal md:table-cell md:border-b md:border-border md:py-3 md:pr-4">
        {name}
        {error ? <p role="alert">{error}</p> : state !== 'idle' && <SaveNote state={state} />}
      </th>
      {cols.map(([k, t]) => (
        <td key={k} className={cell}>
          {label(t)}
          {take ? (
            <Input
              className="w-28 md:w-24"
              inputMode="decimal"
              aria-label={`${i.name}: ${t.toLowerCase()}`}
              value={n[key(k)]}
              onChange={(e) => {
                const next = { ...n, [key(k)]: e.target.value }
                setN(next)
                change(next)
              }}
            />
          ) : (
            n[key(k)] || '—'
          )}
        </td>
      ))}
      {more.map(([t, show]) => (
        <td key={t} className={cell}>
          {label(t)}
          <div>{show(i)}</div>
        </td>
      ))}
    </tr>
  )
}

/** Скільки шити: за тим, що дорожче — недошити чи перешити. */
export function Quantity() {
  const { api, q, take } = useBlock('/collection')
  const why = useWhy()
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
        if (!live.length) return <Soon of="quantity">Спершу потрібні речі.</Soon>
        const id = item || String(live[0].id)
        return (
          <div className="flex flex-col gap-6">
            <Totals t={d.totals} />
            <Grid
              caption="Кольори, розміри, кількість"
              items={live}
              cols={[['colors', 'Кольорів'], ['quantity', 'Кількість']]}
              take={take}
              onSaved={q.setData}
              name={why.name}
              more={[['Розміри', (i) => Object.entries(i.numbers.sizes ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ') || '—']]}
            />
            {why.panel}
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
  const why = useWhy()
  return (
    <Loaded q={q}>
      {(d) => {
        const live = d.items.filter((i: Loose) => i.verdict !== 'drop')
        if (!live.length) return <Soon of="matrix">Матриця складеться з переліку речей.</Soon>
        const sum = (id: number) => d.totals.items.find((t: Loose) => t.id === id) ?? {}
        const one = Object.keys(d.roles).filter((r) => !live.some((i: Loose) => i.role === r))
        return (
          <div className="flex flex-col gap-8">
            <Totals t={d.totals} />
            {one.includes('base') && <p>Немає жодної основи: речі, яку купуватимуть щодня.</p>}
            <Grid
              caption="Матриця"
              items={live}
              cols={[['quantity', 'Кількість'], ['cost', 'Собівартість'], ['price', 'Ціна']]}
              take={take}
              onSaved={q.setData}
              name={why.name}
              more={[
                ['Разом', (i) => money(sum(i.id).money)],
                ['Націнка', (i) => (i.markup ? decimal(i.markup) : '—')],
                ['Роль', (i) => `${i.role_label}${i.card.complex ? ', складна у пошитті' : ''}`],
                ['Колір', (i) => text(i.card.color) || '—'],
              ]}
            />
            {why.panel}
            {d.season && <Season x={d.season} onSaved={q.reload} />}
            <div className="flex flex-col gap-2">
              <Button variant="outline" className="w-fit" disabled={busy} onClick={() => run(() => api.download('/collection/matrix.xlsx', 'matrix.xlsx'))}>
                Завантажити таблицею
              </Button>
              <Err />
            </div>
          </div>
        )
      }}
    </Loaded>
  )
}

/** Чи вистачить, якщо більшість продасться за повною ціною. Рахує сервер, 70% — порада курсу. */
function Season({ x, onSaved }: { x: Loose; onSaved: () => void }) {
  const { q } = useBlock('/money')
  const out = (v: number) => (v >= 0 ? `після оплати партії лишиться ${money(v)}` : `за партію не вистачить ${money(-v)}`)
  return (
    <section className="flex flex-col gap-3">
      <H>{x.result === null ? `Якщо все продасться за повною ціною, ${out(x.all_full)}` : `Якщо ${share(x.share)} продасться за повною ціною, ${out(x.result)}`}</H>
      {x.result !== null && (
        <p>
          Решта йде зі знижкою {share(x.discount)}. Якби все продалося за повною ціною, було б {money(x.all_full)}.
        </p>
      )}
      <Quiet>{share(x.share)} за повною ціною — досвід курсу. Чи буде так у вас, покажуть продажі.</Quiet>
      {q.data && (
        <Discount
          d={q.data}
          onSaved={(v) => {
            q.setData(v)
            onSaved()
          }}
        />
      )}
    </section>
  )
}

/** Попит уп'ятеро більший: скільки це грошей і часу. */
export function Fivefold() {
  const { q } = useBlock('/collection/samples')
  return (
    <Loaded q={q}>
      {(d) => {
        const x = d.fivefold
        if (!x) return <Soon of="fivefold">Щоб порахувати, потрібні кількість і собівартість речей.</Soon>
        return (
          <div className="flex flex-col gap-3">
            <p className="text-lg">
              Уп’ятеро більше — це {x.units} шт. і {money(x.money)}.{x.weeks ? ` Шити їх близько ${Math.ceil(x.weeks)} ${plural(Math.ceil(x.weeks), 'тиждень', 'тижні', 'тижнів')}${x.maker ? `, якщо шиє «${x.maker}»` : ''}.` : ''}
            </p>
            {x.own !== null && x.money > x.own && <p>Своїх грошей у плані {money(x.own)}. Решту довелося б десь узяти або приймати передоплату.</p>}
            {!x.weeks && <Quiet>Скільки це часу, стане видно, коли в таблиці «Виробники» буде записано, скільки шиють за місяць.</Quiet>}
          </div>
        )
      }}
    </Loaded>
  )
}

/** Партія замовлена: що вирішили, на чому це тримається і що лишилося здогадом. У підсумку саме рішення вже стоїть вище. */
export function BatchOrdered({ short }: BlockProps) {
  const { q } = useBlock('/collection/ordered')
  const lines = (title: string, xs: string[]) =>
    xs.length > 0 && (
      <div>
        <p className="font-bold">{title}</p>
        <ul className="list-disc pl-6">
          {xs.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      </div>
    )
  return (
    <Loaded q={q}>
      {(d) => {
        if (!d.ready) return <Soon of="batch_ordered">Ця сторінка складеться, коли ви вирішите замовляти партію.</Soon>
        const unsure = [...d.unsure.map((x: Loose) => `${x.title}: ${x.statement}`), ...(d.numbers.length ? [`Числа навмання: ${d.numbers.join(', ')}`] : [])]
        return (
          <div className="flex flex-col gap-10">
            <section className="flex flex-col gap-3">
              <p className="text-lg">
                Ви замовляєте {d.units} шт. на {money(d.money)}.
              </p>
              {!short && d.decision.statement && <p>{d.decision.statement}</p>}
              {!short && d.decision.reason && <Quiet>Чому: {d.decision.reason}</Quiet>}
            </section>
            {d.items.map((x: Loose) => (
              <section key={x.id} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
                <H>
                  {x.name}
                  {x.quantity ? `, ${x.quantity} шт.` : ''}
                </H>
                {lines('Тримається на', x.solid)}
                {lines('Поки здогад', x.guess)}
                <Why id={x.id} name={x.name} />
              </section>
            ))}
            {lines('Ще здогади', unsure)}
            {d.path.length > 0 && (
              <More title="Рішення, які сюди привели">
                <ol className="flex flex-col gap-3">
                  {d.path.map((x: Loose) => (
                    <li key={x.topic_id}>
                      <b>{x.title}</b>: {x.statement}
                    </li>
                  ))}
                </ol>
              </More>
            )}
            {d.forecasts.length > 0 && (
              <More title="Що ви передбачили">
                <ul className="flex flex-col gap-2">
                  {d.forecasts.map((x: Loose) => (
                    <li key={x.statement}>
                      {x.statement}. Певність {share(x.probability)}
                    </li>
                  ))}
                </ul>
                <Quiet>Після продажів порівняємо з тим, що сталося.</Quiet>
              </More>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

/** Що треба сказати про матеріал: поруч із листком те, що показали перевірки зразків. */
export function MaterialNotes() {
  const all = useBlock('/collection')
  const { q } = useBlock('/collection/samples')
  const names: Record<number, string> = Object.fromEntries((all.q.data?.items ?? []).map((i: Loose) => [i.id, i.name]))
  const done: Loose[] = (q.data?.samples ?? []).flatMap((x: Loose) => x.tests.filter((t: Loose) => t.result || t.passed === false).map((t: Loose) => ({ ...t, item: names[x.id] })))
  return (
    <div className="flex flex-col gap-8">
      {done.length > 0 && (
        <section className="flex flex-col gap-3">
          <H>Що показали перевірки зразків</H>
          <ul className="flex flex-col gap-1">
            {done.map((t) => (
              <li key={t.id}>
                {t.item}, {t.name}: {t.result || 'не пройдено'}
              </li>
            ))}
          </ul>
        </section>
      )}
      <SheetEditor sheetKey="features" heading={false} />
    </div>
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
        if (!d.samples.length) return <Soon of="tests">Спершу потрібні речі.</Soon>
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
    <More fold title="Додати свою">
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
        <More fold title="Змінити межу">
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
            if (!d.samples.length) return <Soon of="samples">Зразки з’являться з переліку речей.</Soon>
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
        {x.votes_hidden && <li>Команда вже голосує. Чужі голоси побачиш, коли віддаси свій у підготовці до кроку 8.</li>}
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
      <Why id={i.id} name={i.name} />
      {take && !deciding && (
        <>
          <Demand i={i} d={d} needed={x.people_needed} onSave={(b) => run(() => api.put(`/collection/items/${i.id}/demand`, b))} />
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

function Demand({ i, d, needed, onSave }: { i: Loose; d: Loose; needed: number; onSave: (b: Loose) => void }) {
  const had = i.demand ?? {}
  const [f, setF] = useState<Record<string, string>>(() => ({ shown: text(had.shown), how: text(had.how), ...Object.fromEntries(Object.keys(d.saw).map((k) => [k, text(had[k])])), p0: had.p0 ? String(had.p0 * 100) : '', p1: had.p1 ? String(had.p1 * 100) : '' }))
  const set = (k: string, v: string) => setF({ ...f, [k]: v })
  return (
    <More fold title="Показати людям і порахувати замовлення">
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
        <p>
          {had.p0 ? 'За цими межами' : 'Поки меж немає, рахуємо від 2%:'} показати треба щонайменше {needed} {plural(needed, 'людині', 'людям', 'людям')}. Менше ще нічого не скаже.
        </p>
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
    <div className="flex flex-col gap-3">
      {i.worn.length > 0 && <p className="font-bold">Хто носив і що сказав</p>}
      <ul className={cn('flex flex-col gap-2', !i.worn.length && 'hidden')}>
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
      <More fold title="Записати, хто носив і що сказав">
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
    </div>
  )
}

function Rounds({ i, onAdd, onCut }: { i: Loose; onAdd: (b: Loose) => void; onCut: (at: number) => void }) {
  const [what, setWhat] = useState('')
  const [spent, setSpent] = useState('')
  return (
    <div className="flex flex-col gap-3">
      {i.rounds.length > 0 && <p className="font-bold">Кола доопрацювання</p>}
      <ol className={cn('flex list-decimal flex-col gap-2 pl-6', !i.rounds.length && 'hidden')}>
        {i.rounds.map((r: Loose, k: number) => (
          <li key={k}>
            {r.what}, {money(r.spent)}{' '}
            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => onCut(k)}>
              прибрати
            </button>
          </li>
        ))}
      </ol>
      <More fold title="Записати коло доопрацювання">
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
    </div>
  )
}
