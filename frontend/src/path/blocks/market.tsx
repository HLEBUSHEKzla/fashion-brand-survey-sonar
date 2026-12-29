import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { toNumber } from '../AnswerField'
import { More, Said, share } from '../bits'
import { day, H, Loaded, Quiet, useBlock, useDo } from './kit'
import { Soon } from './soon'

const money = (n: number) => `${Math.round(n).toLocaleString('uk-UA')} грн`

/** Конкуренти: що видно в них самих. Оцінку моделі відділено від спостережень. */
export function Competitors() {
  const { api, q, take, id } = useBlock<Loose[]>('/competitors')
  const { run, busy, Err } = useDo(q.reload)
  const { canEdit } = useProject()
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.length && <p className="text-lg">Додайте три-п’ять брендів, схожих на вас, і три, які точно не ви.</p>}
          {d.map((c) => (
            <Brand key={c.id} c={c} take={take} busy={busy} save={(facts, notes) => run(() => api.patch(`/competitors/${c.id}`, { facts, notes }))} />
          ))}
          {take && <NewBrand busy={busy} add={(b) => run(() => api.post('/competitors', b))} load={(f) => run(() => api.file('/competitors/import', f))} />}
          <Err />
          {canEdit && (
            <Link to={`/projects/${id}/competitors`} className="w-fit underline underline-offset-4">
              Мапа й докладні профілі
            </Link>
          )}
        </div>
      )}
    </Loaded>
  )
}

const VIEWS: [string, string][] = [
  ['strong', 'Чим сильні'],
  ['weak', 'Де слабкі'],
  ['take', 'Що взяти собі'],
]

function Brand({ c, take, busy, save }: { c: Loose; take: boolean; busy: boolean; save: (facts: Loose, notes: string) => Promise<unknown> }) {
  const f: Loose = c.facts
  return (
    <article className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
      <H>{c.name}</H>
      {c.notes && <p>{c.notes}</p>}
      <dl className="flex flex-col gap-1">
        {VIEWS.filter(([k]) => f[k]).map(([k, label]) => (
          <div key={k}>
            <dt className="inline text-muted-foreground">{label}: </dt>
            <dd className="inline">{f[k]}</dd>
          </div>
        ))}
      </dl>
      {f.prices.length > 0 && <p>{f.prices.map((p: Loose) => `${p.category || 'ціна'}: ${money(p.price)}`).join('; ')}</p>}
      {f.sold_out.length > 0 && <p>Бачили «розпродано»: {f.sold_out.map((x: Loose) => `${x.item}, ${day(x.seen_at)}`).join('; ')}</p>}
      {f.reviews.length > 0 && (
        <More title="Відгуки, які ви виписали">
          {f.reviews.map((r: string, i: number) => (
            <Said key={i} quote={r} />
          ))}
        </More>
      )}
      {c.profile?.positioning && (
        <More title="Як це бачить модель">
          <p>{c.profile.positioning}</p>
          {c.profile.overlap && <p>{c.profile.overlap}</p>}
          <Quiet>Це оцінка за вашими нотатками, а не факт.</Quiet>
        </More>
      )}
      {take && (
        <More fold title="Дописати, що побачили">
          <Notes c={c} busy={busy} save={save} />
        </More>
      )}
    </article>
  )
}

/** Одна форма на все, що можна побачити в чужому магазині. Порожнє не чіпає вже записаного. */
function Notes({ c, busy, save }: { c: Loose; busy: boolean; save: (facts: Loose, notes: string) => Promise<unknown> }) {
  const f: Loose = c.facts
  const blank = { notes: c.notes ?? '', strong: f.strong, weak: f.weak, take: f.take, category: '', price: '', sold: '', review: '' }
  const [v, setV] = useState<Record<string, string>>(blank)
  const set = (k: string) => (e: { target: { value: string } }) => setV({ ...v, [k]: e.target.value })
  const price = toNumber(v.price)
  return (
    <form
      className="flex max-w-xl flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        void save(
          {
            prices: price > 0 ? [...f.prices, { category: v.category, price }] : f.prices,
            sold_out: v.sold.trim() ? [...f.sold_out, { item: v.sold }] : f.sold_out,
            reviews: v.review.trim() ? [...f.reviews, v.review] : f.reviews,
            strong: v.strong,
            weak: v.weak,
            take: v.take,
          },
          v.notes,
        ).then(() => setV({ ...v, category: '', price: '', sold: '', review: '' }))
      }}
    >
      {VIEWS.map(([k, label]) => (
        <label key={k} className="flex flex-col gap-2">
          <span className="font-bold">{label}</span>
          <Input value={v[k]} onChange={set(k)} />
        </label>
      ))}
      <div className="flex flex-wrap gap-4">
        <label className="flex min-w-40 flex-1 flex-col gap-2">
          <span className="font-bold">Річ</span>
          <Input value={v.category} onChange={set('category')} />
        </label>
        <label className="flex w-36 flex-col gap-2">
          <span className="font-bold">Ціна, грн</span>
          <Input inputMode="decimal" value={v.price} onChange={set('price')} />
        </label>
      </div>
      <label className="flex flex-col gap-2">
        <span className="font-bold">Що сьогодні «розпродано»</span>
        <Input value={v.sold} onChange={set('sold')} />
        <Quiet>Загляньте ще раз за тиждень. Один раз може бути випадковістю.</Quiet>
      </label>
      <label className="flex flex-col gap-2">
        <span className="font-bold">Відгук, який варто запам’ятати</span>
        <Textarea rows={2} value={v.review} onChange={set('review')} />
      </label>
      <label className="flex flex-col gap-2">
        <span className="font-bold">Інші нотатки</span>
        <Textarea rows={2} value={v.notes} onChange={set('notes')} />
      </label>
      <Button type="submit" variant="outline" className="w-fit" disabled={busy}>
        Записати
      </Button>
    </form>
  )
}

function NewBrand({ busy, add, load }: { busy: boolean; add: (b: Loose) => Promise<unknown>; load: (f: File) => Promise<unknown> }) {
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [notes, setNotes] = useState('')
  const [file, setFile] = useState<File | null>(null)
  return (
    <div className="grid gap-8 md:grid-cols-2">
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          void add({ name, url, notes }).then(() => {
            setName('')
            setUrl('')
            setNotes('')
          })
        }}
      >
        <h3 className="font-bold">Додати бренд</h3>
        <Input required aria-label="Назва бренду" placeholder="Назва" value={name} onChange={(e) => setName(e.target.value)} />
        <Input aria-label="Посилання" placeholder="Посилання" value={url} onChange={(e) => setUrl(e.target.value)} />
        <Input aria-label="Що в ньому помітили" placeholder="Що помітили" value={notes} onChange={(e) => setNotes(e.target.value)} />
        <Button type="submit" variant="outline" className="w-fit" disabled={busy || !name.trim()}>
          Додати
        </Button>
      </form>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          if (file) void load(file)
        }}
      >
        <h3 className="font-bold">Або таблицею</h3>
        <Quiet>Файл CSV. Стовпчики: бренд, річ, ціна, розпродано, дата (2026-05-14), відгук, сильне, слабке, що взяти. Обов’язковий лише перший.</Quiet>
        <input type="file" accept=".csv" aria-label="Таблиця конкурентів" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <Button type="submit" variant="outline" className="w-fit" disabled={busy || !file}>
          Завантажити
        </Button>
      </form>
    </div>
  )
}

/** Ціни в тій самій категорії поруч із тим, що назвали люди. */
export function Prices() {
  const { api, q, id } = useBlock<Loose[]>('/competitors/prices')
  const words = useApi(() => api.get('/words'), [id])
  const p = words.data?.price
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-6">
          {!d.length && !words.loading && (
            <Soon of="prices" what={p && ['Найменша, середня й найбільша ціна в кожній категорії']}>
              Цін конкурентів ще немає. Випишіть їх на екрані «Конкуренти».
            </Soon>
          )}
          {d.map((c) => (
            <p key={c.category} className="text-lg">
              {c.category[0].toUpperCase() + c.category.slice(1)}: від {money(c.min)} до {money(c.max)}, посередині {money(c.median)}. Найдешевше {c.cheapest}, найдорожче {c.dearest}.
              {c.brands < 3 && <span className="text-muted-foreground"> Поки лише {c.brands} {plural(c.brands, 'бренд', 'бренди', 'брендів')}.</span>}
            </p>
          ))}
          {p && (
            <section className="flex flex-col gap-2">
              <H>Що назвали люди</H>
              <p className="text-lg">
                Від {money(p.low)} до {money(p.high)}: дешевше викликає підозру, дорожче відлякує. Посередині {money(p.named)}.
              </p>
              <p>
                В анкетах люди завищують у середньому на {share(p.bias)}. Без цього завищення вийде близько {money(p.corrected)}.
              </p>
              <Quiet>
                Відповіли {p.n} {plural(p.n, 'людина', 'людини', 'людей')}. Поправка середня за багатьма дослідженнями, у вашій категорії може бути інша.
              </Quiet>
            </section>
          )}
          <Quiet>Ціна конкурента показує, що продають. Чи за нею купують, видно лише там, де річ закінчується.</Quiet>
        </div>
      )}
    </Loaded>
  )
}
