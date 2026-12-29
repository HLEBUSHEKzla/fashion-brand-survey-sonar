import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AccentText } from '@/components/page'
import { InlineError, Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { plural } from '@/lib/utils'
import { pathApi } from './api'
import { Hints, Lines, MainButton, ModelButton, More, Now, Trouble } from './bits'
import { SHARED_SHEETS, WORK_TITLES, whereTo } from './links'
import { StartMeeting } from './StartMeeting'
import type { Decision, StepView } from './types'

/** Головний екран шляху: де ми, що зробити зараз, що буде далі. */
export function StepPage() {
  const { id, project } = useProject()
  const { n: raw } = useParams()
  const n = Number(raw)
  const api = pathApi(id)
  const step = useApi(() => api.step(n), [id, n])
  useTitle(step.data ? `Зустріч ${n}. ${step.data.title}` : undefined)
  if (step.error && !step.data) return <Trouble error={step.error} onRetry={step.reload} />
  if (!step.data) return <Spinner />
  const d = step.data
  const canAct = d.me.participant || d.me.host
  const readable = d.me.host && d.model.needed && (d.people.some((p) => p.sent) || d.decisions.length > 0)

  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <header className="flex flex-col gap-4">
        <p className="label-caps text-muted-foreground">
          {n > 8 ? 'Крок' : 'Зустріч'} {n} · {d.title}
        </p>
        <h1 className="display-1 [&_em]:text-inherit">
          <AccentText text={d.heading} />
        </h1>
        <p className="text-lg text-muted-foreground">{d.goal}</p>
      </header>

      <NowCard d={d} pid={id} viewer={!canAct && project?.role === 'viewer'} />

      <Hints hints={d.hints} step={n} onDismiss={canAct ? (code, reason) => api.dismiss(n, code, reason).then(step.reload) : undefined} />

      {readable && (
        <ModelButton price={d.model.price} doing="Перечитує відповіді й рішення цього кроку і шукає, де вони не сходяться." run={() => api.readHints(n).then(step.reload)}>
          Перечитати наші відповіді
        </ModelButton>
      )}

      {d.state === 'waiting' && <Waiting d={d} />}
      {d.differ.length > 0 && ['ready', 'meeting'].includes(d.state) && (
        <section className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">Де ви розійшлися</h2>
          <ul className="list-disc pl-6 text-lg">
            {d.differ.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </section>
      )}
      {d.returns.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">Ви хотіли до цього повернутися</h2>
          <ul className="flex flex-col gap-2">
            {d.returns.map((r) => (
              <li key={r.topic_id}>
                <Link className="font-bold underline underline-offset-4" to={whereTo(id, r.step, `topic:${r.topic_id}`)}>
                  {r.title}
                </Link>
                {r.note && <span className="text-muted-foreground"> — {r.note}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}

      <Decisions items={d.decisions} step={n} canAct={canAct} onKept={step.reload} />

      {d.bring.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">З чим повертаєтеся</h2>
          <ul className="flex flex-col gap-2">
            {d.bring.map((b) => (
              <li key={b.text} className="flex gap-3">
                <span aria-hidden>{b.ok ? '✓' : '○'}</span>
                <span>
                  <span className="sr-only">{b.ok ? 'Є: ' : 'Бракує: '}</span>
                  {b.ok ? (
                    b.text
                  ) : (
                    <Link className="underline underline-offset-4" to={whereTo(id, n, b.to)}>
                      {b.do}
                    </Link>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Tables d={d} pid={id} />

      <footer className="flex flex-col gap-4 border-t border-border pt-6">
        {d.next && (
          <p className="text-lg">
            Далі:{' '}
            <Link to={whereTo(id, n, `step:${d.next.n}`)} className="font-bold underline underline-offset-4">
              {d.next.title}
            </Link>
          </p>
        )}
        <More title="Навіщо цей крок">
          <Lines text={d.lesson} />
          {d.glossary && <p className="text-muted-foreground">{d.glossary}</p>}
        </More>
        <More title="Коли його досить">
          <ul className="flex flex-col gap-1">
            {d.minimum.map((m) => (
              <li key={m.text}>
                <span aria-hidden>{m.ok ? '✓ ' : '○ '}</span>
                <span className="sr-only">{m.ok ? 'є: ' : 'бракує: '}</span>
                {m.text}
              </li>
            ))}
          </ul>
        </More>
        {d.dismissed.length > 0 && (
          <More title={`Вказівки, які ви відхилили (${d.dismissed.length})`}>
            {d.dismissed.map((x, i) => (
              <div key={i}>
                <p>{x.text}</p>
                <p className="text-muted-foreground">
                  {x.by}: {x.reason}
                </p>
              </div>
            ))}
          </More>
        )}
        {d.open_questions > 0 && (
          <Link to={`/projects/${id}/open-questions`} className="w-fit underline underline-offset-4">
            {d.open_questions} {plural(d.open_questions, 'запитання лишилося', 'запитання лишилися', 'запитань лишилися')} без відповіді
          </Link>
        )}
      </footer>
    </div>
  )
}

function NowCard({ d, pid, viewer }: { d: StepView; pid: string; viewer: boolean }) {
  const { now } = d
  if (viewer) return <p className="text-lg">{d.state_words}. Відповідають засновники, а тобі видно, що вони вже вирішили.</p>
  return (
    <Now title={now.title} text={now.text}>
      {now.to === 'review' && (
        <MainButton asChild>
          <a href="#still-ours">Глянути рішення</a>
        </MainButton>
      )}
      {now.button &&
        (now.to === 'meeting' && !d.meeting ? (
          <StartMeeting n={d.n} price={d.meeting_price}>
            {now.button}
          </StartMeeting>
        ) : (
          <MainButton asChild>
            <Link to={whereTo(pid, d.n, now.to)}>{now.button}</Link>
          </MainButton>
        ))}
      {d.state !== 'done' && d.me.sent && d.me.participant && now.to !== 'prepare' && now.to !== 'review' && (
        <Link to={whereTo(pid, d.n, 'prepare')} className="underline underline-offset-4">
          Переглянути свої відповіді
        </Link>
      )}
      {(d.state === 'after' || d.state === 'done') && (
        <Link to={whereTo(pid, d.n, 'summary')} className="underline underline-offset-4">
          Підсумок зустрічі
        </Link>
      )}
    </Now>
  )
}

function Waiting({ d }: { d: StepView }) {
  return (
    <ul className="flex flex-col gap-1">
      {d.people.map((p) => (
        <li key={p.name}>
          {p.name}: {p.sent ? 'відповідь є' : 'ще відповідає'}
        </li>
      ))}
    </ul>
  )
}

/** Рішення кроку. Ті, чия підстава змінилася, стоять першими: лишити чи обговорити знову. */
function Decisions({ items, step, canAct, onKept }: { items: Decision[]; step: number; canAct: boolean; onKept: () => Promise<void> }) {
  const { id } = useProject()
  if (!items.length) return null
  const stale = items.filter((d) => d.stale.length)
  const rest = items.filter((d) => !d.stale.length && d.outcome !== 'later')
  return (
    <>
      {stale.length > 0 && (
        <section id="still-ours" className="flex scroll-mt-6 flex-col gap-6">
          <h2 className="font-serif text-2xl">Чи це ще ваше рішення?</h2>
          {stale.map((d) => (
            <Stale key={d.id} d={d} step={step} canAct={canAct} onKept={onKept} />
          ))}
        </section>
      )}
      {rest.length > 0 && (
        <section className="flex flex-col gap-6">
          <h2 className="font-serif text-2xl">Що ви вирішили</h2>
          <dl className="flex flex-col gap-4">
            {rest.map((d) => (
              <div key={d.id} className="flex flex-col gap-1">
                <dt className="flex flex-wrap items-baseline gap-x-3">
                  <span className="font-bold">{d.title}</span>
                  <span className="text-muted-foreground">
                    {d.outcome === 'check' ? 'перевіряємо · ' : ''}
                    {d.ground_label}
                  </span>
                </dt>
                <dd className="text-lg">
                  <Lines text={d.statement} />
                </dd>
              </div>
            ))}
          </dl>
          <Link to={`/projects/${id}/book`} className="w-fit underline underline-offset-4">
            Усі рішення — у книзі бренду
          </Link>
        </section>
      )}
    </>
  )
}

function Stale({ d, step, canAct, onKept }: { d: Decision; step: number; canAct: boolean; onKept: () => Promise<void> }) {
  const { id } = useProject()
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  return (
    <div className="flex flex-col gap-3 border-l-4 border-foreground pl-4">
      <p className="font-bold">{d.title}</p>
      <Lines text={d.statement} />
      <p>Змінилося: {d.stale.map((x) => x.because).join('; ')}</p>
      {canAct && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            pathApi(id).keep(d.id, reason).then(onKept, (x: Error) => setError(x.message))
          }}
        >
          <label htmlFor={`keep-${d.id}`}>Лишаємо як є, бо</label>
          <Textarea id={`keep-${d.id}`} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
          <InlineError message={error} />
          <div className="flex flex-wrap items-center gap-6">
            <Button type="submit" variant="outline" size="sm">
              Лишаємо
            </Button>
            <Link to={whereTo(id, step, `topic:${d.topic_id}`)} className="underline underline-offset-4">
              Обговорити знову
            </Link>
          </div>
        </form>
      )}
    </div>
  )
}

/** Робочі екрани кроку: згорнуті, доки не знадобляться. */
function Tables({ d, pid }: { d: StepView; pid: string }) {
  const sheets = Object.fromEntries(d.sheets.map((s) => [s.id, s]))
  const link = (to: string, title: string, note = '') => (
    <li key={to}>
      <Link to={whereTo(pid, d.n, to)} className="underline underline-offset-4">
        {title}
      </Link>
      {note && <span className="text-muted-foreground"> {note}</span>}
    </li>
  )
  const known = new Set(d.work.filter((w) => w.startsWith('sheet:')).map((w) => w.slice(6)))
  return (
    <More title="Усе, з чого складається цей крок">
      <ul className="flex flex-col gap-2">
        {d.work.map((w) => {
          const [kind, key] = w.split(':')
          if (kind !== 'sheet') return link(`work:${w}`, WORK_TITLES[w] ?? w)
          const own = sheets[key]
          return link(w, own?.title ?? SHARED_SHEETS[key] ?? key, own && !own.filled ? '· ще порожньо' : '')
        })}
        {d.sheets.filter((s) => !known.has(s.id)).map((s) => link(`sheet:${s.id}`, s.title, s.filled ? '' : '· ще порожньо'))}
      </ul>
      {d.extra.maker_questions && d.extra.maker_questions.length > 0 && (
        <More title="Що запитати у виробника">
          <ul className="list-disc pl-6">
            {d.extra.maker_questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </More>
      )}
    </More>
  )
}
