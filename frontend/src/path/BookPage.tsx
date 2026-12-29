import { useState } from 'react'
import { Link, Navigate, NavLink, useParams, useSearchParams } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { cn } from '@/lib/utils'
import { pathApi } from './api'
import { Lines, More, Trouble } from './bits'
import { Picture } from './blocks/collection'
import { Pick, Quiet, Table, useDo } from './blocks/kit'

/** Книга бренду: зміст ліворуч, сторінка праворуч. Її читають, а не заповнюють. */
export function BookPage() {
  const { id } = useProject()
  const { page } = useParams()
  const [params, setParams] = useSearchParams()
  const view = params.get('view') ?? 'all'
  const api = pathApi(id)
  const q = useApi(() => api.get(`/book?view=${view}`), [id, view])
  const { run, busy, Err } = useDo()
  const pages: Loose[] = q.data?.pages ?? []
  const ahead: Loose[] = q.data?.ahead ?? []
  const now = [...pages, ...ahead].find((p) => p.key === page)
  useTitle(now ? `${now.title}. Книга бренду` : 'Книга бренду')
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  const d = q.data
  const tail = view === 'all' ? '' : `?view=${view}`
  if (!pages.length && !ahead.length)
    return (
      <div className="flex max-w-2xl flex-col gap-6">
        <h1 className="display-1">книга бренду</h1>
        <p className="text-lg">{view === 'all' ? 'Тут поки порожньо. Сторінки з’являються самі, коли ви домовляєтесь на зустрічах.' : 'Для цього читача поки нічого показати.'}</p>
        <Link to={view === 'all' ? `/projects/${id}` : `/projects/${id}/book`} className="w-fit underline underline-offset-4">
          {view === 'all' ? 'До кроку' : 'До всієї книги'}
        </Link>
      </div>
    )
  if (!now) return <Navigate to={`/projects/${id}/book/${(pages[0] ?? ahead[0]).key}${tail}`} replace />
  const get = (one: string) => run(() => api.download(`/book.docx?view=${view}${one ? `&page=${one}` : ''}`, one ? `brand-${one}.docx` : `brand-${view}.docx`))
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[14rem_minmax(0,1fr)] lg:gap-16">
      <aside className="flex flex-col gap-8">
        <p className="font-serif text-3xl">{d.name}</p>
        <nav aria-label="Зміст книги">
          <ul className="flex flex-wrap gap-x-6 lg:flex-col">
            {pages.map((p) => (
              <li key={p.key}>
                <NavLink to={`/projects/${id}/book/${p.key}${tail}`} className={({ isActive }) => cn('block py-2', isActive ? 'font-bold' : 'underline decoration-1 underline-offset-4')}>
                  {p.title}
                </NavLink>
              </li>
            ))}
          </ul>
          {ahead.length > 0 && (
            <>
              <p className="mt-6 text-muted-foreground">З’являться далі</p>
              <ul className="flex flex-wrap gap-x-6 lg:flex-col">
                {ahead.map((p) => (
                  <li key={p.key}>
                    <NavLink to={`/projects/${id}/book/${p.key}${tail}`} className={({ isActive }) => cn('block py-2', isActive ? 'font-bold' : 'text-muted-foreground underline decoration-1 underline-offset-4')}>
                      {p.title}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </>
          )}
        </nav>
        <More title="Вивантажити">
          <Pick label="Для кого" value={view} options={d.views.map((v: Loose) => [v.key, v.title])} onChange={(v) => setParams(v === 'all' ? {} : { view: v })} />
          <Button variant="outline" size="sm" className="w-fit" disabled={busy || !pages.length} onClick={() => get('')}>
            Усе це
          </Button>
          <Button variant="outline" size="sm" className="w-fit" disabled={busy || !now.blocks} onClick={() => get(now.key)}>
            Лише цю сторінку
          </Button>
          <Err />
        </More>
        {d.platform && (
          <>
            <Quiet>
              Платформа: версія {d.platform.version} від {new Date(d.platform.at).toLocaleDateString('uk-UA')}
            </Quiet>
            {d.platform.version > 1 && <Versions now={d.platform.version} />}
          </>
        )}
      </aside>
      <article className="flex max-w-3xl flex-col gap-12">
        <h1 className="display-1">{now.title.toLowerCase()}</h1>
        {now.blocks ? now.blocks.map((b: Loose, i: number) => <Entry key={`${b.key}-${i}`} b={b} onChange={q.reload} />) : <Ahead p={now} />}
      </article>
    </div>
  )
}

/** Сторінка, якої ще немає: звідки вона візьметься і що на ній буде. */
function Ahead({ p }: { p: Loose }) {
  const { id } = useProject()
  return (
    <section className="flex flex-col gap-6">
      <p className="text-lg">
        Цієї сторінки ще немає. Вона складеться з рішень на {p.steps.length > 1 ? 'кроках' : 'кроці'}{' '}
        {p.steps.map((s: Loose, i: number) => (
          <span key={s.n}>
            {i > 0 && ' і '}
            <Link to={`/projects/${id}/steps/${s.n}`} className="underline underline-offset-4">
              {s.n}. {s.title}
            </Link>
          </span>
        ))}
        .
      </p>
      <h2 className="text-lg font-bold">Що тут буде</h2>
      <dl className="flex flex-col gap-4">
        {p.about.map((t: Loose) => (
          <div key={t.title}>
            <dt className="font-bold">{t.title}</dt>
            <dd>{t.ask}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** Попередні версії платформи: видно, як змінювалася думка. */
function Versions({ now }: { now: number }) {
  const { id } = useProject()
  const [open, setOpen] = useState(false)
  const q = useApi(() => pathApi(id).get('/book/platform'), [id], { enabled: open })
  const rows: Loose[] = (q.data?.versions ?? []).filter((v: Loose) => v.version !== now)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="w-fit cursor-pointer underline decoration-1 underline-offset-4">Якою вона була раніше</summary>
      <div className="mt-3 flex flex-col gap-6">
        {rows.map((v) => (
          <div key={v.version} className="flex flex-col gap-2">
            <Quiet>
              Версія {v.version} від {new Date(v.at).toLocaleDateString('uk-UA')}
            </Quiet>
            <Lines text={v.text} />
          </div>
        ))}
      </div>
    </details>
  )
}

function Entry({ b, onChange }: { b: Loose; onChange: () => unknown }) {
  const { id, canTake } = useProject()
  const from = b.kind === 'decision'
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-bold">{b.title}</h2>
      {b.text && (
        <div className={cn(from && String(b.text).length < 160 ? 'font-serif text-2xl' : 'text-lg')}>
          <Lines text={b.text} />
        </div>
      )}
      {b.items?.length > 0 && (
        <ul className="list-disc pl-6 text-lg">
          {b.items.map((x: string, i: number) => (
            <li key={i}>{x}</li>
          ))}
        </ul>
      )}
      {b.images?.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-3">
          {b.images.map((x: Loose) => (
            <li key={x.id}>
              <Picture id={x.id} alt={x.caption} />
              {x.caption}
            </li>
          ))}
        </ul>
      )}
      {b.table && <Table caption={b.title} head={b.table.head} rows={b.table.rows} />}
      <Quiet>
        {b.ground_label}
        {b.outcome === 'check' && ' · ще перевіряємо'}
        {b.note && ` · ${b.note}`}
      </Quiet>
      {b.stale?.length > 0 && <Stale b={b} canTake={canTake} onChange={onChange} />}
      {from && <Story id={id} b={b} />}
    </section>
  )
}

/** Підстава змінилася після рішення. Або обговорити знову, або записати, чому лишаємо. */
function Stale({ b, canTake, onChange }: { b: Loose; canTake: boolean; onChange: () => unknown }) {
  const { id } = useProject()
  const [reason, setReason] = useState('')
  const { run, busy, Err } = useDo(onChange)
  return (
    <div className="flex flex-col items-start gap-3 border-l-2 border-foreground pl-4">
      <p>
        Варто переглянути: {b.stale.map((x: Loose) => x.because ?? `змінилося ${x.name}`).join('; ')}.{' '}
        <Link to={`/projects/${id}/steps/${b.step}/meeting?topic=${b.topic_id}`} className="font-bold underline underline-offset-4">
          Обговорити знову
        </Link>
      </p>
      {canTake && (
        <More fold title="Лишаємо як є">
          <form
            className="flex flex-wrap gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              void run(() => pathApi(id).keep(b.id, reason))
            }}
          >
            <Input aria-label="Чому лишаємо" placeholder="Чому" value={reason} onChange={(e) => setReason(e.target.value)} />
            <Button type="submit" size="sm" variant="outline" disabled={busy || reason.trim().length < 3}>
              Записати
            </Button>
            <Err />
          </form>
        </More>
      )}
    </div>
  )
}

/** Чому так вирішили, що заперечували і як було раніше. */
function Story({ id, b }: { id: string; b: Loose }) {
  if (!b.reason && !b.objections?.length && b.version < 2) return null
  return (
    <More title="Як до цього дійшли">
      {b.reason && <p>Чому: {b.reason}</p>}
      {b.objections?.map((o: Loose, i: number) => (
        <p key={i}>Заперечення: {o.text}</p>
      ))}
      {b.version > 1 && <Before id={id} b={b} />}
      <Quiet>
        Записано {new Date(b.created_at).toLocaleDateString('uk-UA')}
        {b.by && `, ${b.by}`}
      </Quiet>
    </More>
  )
}

function Before({ id, b }: { id: string; b: Loose }) {
  const q = useApi(() => pathApi(id).get<Loose[]>(`/journey/steps/${b.step}/topics/${b.topic_id}/history`), [id, b.topic_id])
  const rows = (Array.isArray(q.data) ? q.data : []).filter((x) => x.id !== b.id && x.statement)
  return rows.length ? (
    <ul className="flex flex-col gap-2">
      {rows.map((x) => (
        <li key={x.id}>
          {new Date(x.created_at).toLocaleDateString('uk-UA')} було: {x.statement}
        </li>
      ))}
    </ul>
  ) : null
}
