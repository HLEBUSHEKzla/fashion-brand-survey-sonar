import { Link } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { cn } from '@/lib/utils'
import { pathApi } from './api'
import { small, Trouble } from './bits'
import { whereTo } from './links'
import { OUTCOME, workOf } from './StepContents'
import type { PathMap } from './types'

type Row = PathMap['steps'][number]

/** Увесь шлях на одній сторінці: що питають, що обговорюють, що робите і з чим виходите. */
export function MapPage() {
  const { id } = useProject()
  const q = useApi(() => pathApi(id).map(), [id])
  useTitle('Увесь шлях')
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  const { steps } = q.data
  return (
    <div className="flex flex-col gap-12">
      <header className="flex max-w-3xl flex-col gap-4">
        <h1 className="display-1">увесь шлях</h1>
        <p className="text-lg">Вісім зустрічей від ідеї до рішення про партію, а потім запуск, перші продажі й наступне коло. Тут видно все наперед. Відкрити можна будь-який крок, навіть якщо до нього ще далеко.</p>
        <nav aria-label="Кроки">
          <ol className="flex flex-wrap gap-x-6 gap-y-1">
            {steps.map((s) => (
              <li key={s.n}>
                <a href={`#step-${s.n}`} className="flex min-h-11 items-center underline underline-offset-4 sm:min-h-0">
                  {s.n}. {s.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>
      </header>
      <ol className="flex flex-col gap-14">
        {steps.map((s) => (
          <Step key={s.n} s={s} pid={id} />
        ))}
      </ol>
    </div>
  )
}

function Step({ s, pid }: { s: Row; pid: string }) {
  const own = s.questions.filter((q) => !q.host)
  const host = s.questions.filter((q) => q.host)
  const parts = [...new Set(own.map((q) => q.part))]
  const ask = (items: Row['questions']) => (
    <ul className="flex flex-col gap-1.5">
      {items.map((q) => (
        <li key={q.id}>
          {q.text}
          {q.done && <Ok />}
        </li>
      ))}
    </ul>
  )
  return (
    <li id={`step-${s.n}`} className={cn('flex scroll-mt-52 flex-col gap-6 border-t-2 pt-6 sm:scroll-mt-32', s.current ? 'border-primary' : 'border-foreground')}>
      <div className="flex max-w-3xl flex-col gap-2">
        <h2 className="font-serif text-3xl">
          <Link to={whereTo(pid, s.n, 'step')} className="underline decoration-1 underline-offset-4">
            {s.n}. {s.title}
          </Link>
        </h2>
        <p className={cn(s.current ? 'font-bold text-primary' : 'text-muted-foreground')}>
          {s.current && 'Ви тут: '}
          {s.later ? 'після рішення про партію' : s.state_words}
        </p>
        <p className="text-lg">{s.goal}</p>
      </div>
      <div className="grid gap-x-10 gap-y-8 md:grid-cols-2 xl:grid-cols-3">
        <Column title="Кожен відповідає сам">
          {parts.map((p) => (
            <div key={p} className="flex flex-col gap-1.5">
              {parts.length > 1 && <h4 className="text-muted-foreground">{s.parts[p] ?? `Частина ${p}`}</h4>}
              {ask(own.filter((q) => q.part === p))}
            </div>
          ))}
          {host.length > 0 && (
            <div className="flex flex-col gap-1.5">
              <h4 className="text-muted-foreground">Ведучий</h4>
              {ask(host)}
            </div>
          )}
        </Column>
        <Column title="Обговорюєте разом">
          <ol className="flex flex-col gap-3">
            {s.topics.map((t) => (
              <li key={t.id}>
                <p>
                  <span className="font-bold">{t.title}</span>
                  {t.outcome && <span className="text-muted-foreground"> · {OUTCOME[t.outcome]}</span>}
                </p>
                <p>{t.ask}</p>
              </li>
            ))}
          </ol>
        </Column>
        <div className="flex flex-col gap-8 md:max-xl:col-span-2 md:max-xl:grid md:max-xl:grid-cols-2 md:max-xl:gap-x-10">
          <Column title="Робочі екрани">
            <ul className="flex flex-col gap-1.5">
              {workOf(s).map((w) => (
                <li key={w.to}>
                  <Link to={whereTo(pid, s.n, w.to)} className="underline decoration-1 underline-offset-4">
                    {w.title}
                  </Link>
                </li>
              ))}
            </ul>
          </Column>
          <Column title="З чим виходите">
            <ul className="flex flex-col gap-1.5">
              {s.minimum.map((m) => (
                <li key={m.text}>
                  {m.text}
                  {m.ok && <Ok />}
                </li>
              ))}
            </ul>
          </Column>
          <Column title="Після зустрічі">
            <p>{s.after.out}</p>
            {s.after.early && <p className="text-muted-foreground">Почати вже зараз: {small(s.after.early)}</p>}
          </Column>
        </div>
      </div>
    </li>
  )
}

const Ok = () => (
  <span>
    <span aria-hidden>{'\u00a0'}✓</span>
    <span className="sr-only"> (є)</span>
  </span>
)

function Column({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h3 className="label-caps text-muted-foreground">{title}</h3>
      {children}
    </section>
  )
}
