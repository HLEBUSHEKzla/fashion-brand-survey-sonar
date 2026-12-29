import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { cn, plural } from '@/lib/utils'
import { small } from './bits'
import { SHARED_SHEETS, WORK_ABOUT, WORK_TITLES, whereTo } from './links'
import type { Contents, StepView } from './types'

export const OUTCOME: Record<string, string> = { agreed: 'домовились', check: 'перевіримо', later: 'повернемось' }

/** Відкриваються після власного прогнозу: після результату кожен «завжди так і думав». */
export const RESULTS = ['heard', 'ours', 'sides', 'words', 'links', 'portraits']

const Mark = ({ ok }: { ok: boolean }) => (
  <span className="w-5 shrink-0">
    <span aria-hidden>{ok ? '✓' : '○'}</span>
    <span className="sr-only">{ok ? 'є: ' : 'ще немає: '}</span>
  </span>
)

export type Work = { to: string; title: string; about: string; fields: string[]; filled: boolean | null; block: string }

/** Робочі екрани й таблиці кроку одним переліком, у тому порядку, в якому вони знадобляться. */
export function workOf(d: Contents): Work[] {
  const sheets = Object.fromEntries(d.sheets.map((s) => [s.id, s]))
  const sheet = (id: string): Work => ({ to: `sheet:${id}`, title: sheets[id]?.title ?? SHARED_SHEETS[id] ?? id, about: sheets[id]?.note ?? '', fields: sheets[id]?.fields ?? [], filled: sheets[id]?.filled ?? null, block: '' })
  const listed = d.work.filter((w) => w.startsWith('sheet:')).map((w) => w.slice(6))
  return [
    ...d.work.map((w) => (w.startsWith('sheet:') ? sheet(w.slice(6)) : { to: `work:${w}`, title: WORK_TITLES[w] ?? w, about: WORK_ABOUT[w] ?? '', fields: [], filled: null, block: w })),
    ...d.sheets.filter((s) => !listed.includes(s.id)).map((s) => sheet(s.id)),
  ]
}

function Part({ id, title, lead, children }: { id: string; title: string; lead?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} className="flex scroll-mt-52 flex-col gap-4 sm:scroll-mt-32">
      <h3 className="font-serif text-2xl">{title}</h3>
      {lead && <p className="text-muted-foreground">{lead}</p>}
      {children}
    </section>
  )
}

const asks = (n: number) => `${n} ${plural(n, 'запитання', 'запитання', 'запитань')}`

/** Після зустрічі «що робити далі» вже стоїть угорі як головне, вдруге не повторюємо. */
const told = (d: StepView) => d.state === 'after'

/** Зміст кроку одним рядком: видно, скільки всього попереду, і можна перейти до потрібного. */
export function StepIndex({ d }: { d: StepView }) {
  const work = workOf(d).length
  const parts = [
    ['questions', asks(d.questions.filter((q) => !q.host).length)],
    ...(d.bring.length ? [['bring', 'з чим прийти']] : []),
    ['topics', `${d.topics.length} ${plural(d.topics.length, 'тема', 'теми', 'тем')} зустрічі`],
    ['work', `${work} ${plural(work, 'робочий екран', 'робочі екрани', 'робочих екранів')}`],
    ['minimum', 'коли крок готовий'],
    ...(told(d) ? [] : [['after', 'що після зустрічі']]),
  ]
  return (
    <nav aria-labelledby="step-index" className="flex flex-col gap-1">
      <p id="step-index" className="text-muted-foreground">
        На цьому кроці:
      </p>
      <ul className="flex flex-wrap gap-x-6 gap-y-1">
        {parts.map(([to, text]) => (
          <li key={to}>
            <a href={`#${to}`} className="flex min-h-11 items-center underline underline-offset-4 sm:min-h-0">
              {text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  )
}

/** Усе, що є на кроці, по порядку. Видно завжди: і коли до кроку ще далеко, і коли його пройдено. */
export function StepContents({ d, pid }: { d: StepView; pid: string }) {
  const own = d.questions.filter((q) => !q.host)
  const host = d.questions.filter((q) => q.host)
  const parts = [...new Set(own.map((q) => q.part))]
  const must = own.filter((q) => q.part === 1).length
  const work = workOf(d)
  return (
    <section aria-labelledby="contents" className="flex flex-col gap-12 border-t border-border pt-10">
      <h2 id="contents" className="font-serif text-3xl">
        Що є на цьому кроці
      </h2>

      <Part
        id="questions"
        title="Спершу кожен відповідає сам"
        lead={`${asks(must)}, приблизно ${d.minutes} хвилин.${own.length > must ? ` Ще ${own.length - must} за бажанням.` : ''} Відповіді інших відкриються, коли надішлеш свої: так думки не підлаштовуються одна під одну.`}
      >
        {parts.map((p) => (
          <div key={p} className="flex flex-col gap-3">
            {parts.length > 1 && (
              <h4 className="font-bold">
                {d.parts[p] ?? `Частина ${p}`}
                {p > 1 && <span className="font-normal text-muted-foreground"> · за бажанням</span>}
              </h4>
            )}
            <Asked items={own.filter((q) => q.part === p)} d={d} pid={pid} />
          </div>
        ))}
        {host.length > 0 && (
          <div className="flex flex-col gap-3">
            <h4 className="font-bold">Окремо для ведучого</h4>
            <Asked items={host} d={d} pid={pid} />
          </div>
        )}
      </Part>

      {d.bring.length > 0 && (
        <Part id="bring" title="З чим прийти на зустріч">
          <ul className="flex flex-col gap-4">
            {d.bring.map((b) => (
              <li key={b.text} className="flex">
                <Mark ok={b.ok} />
                <div>
                  {b.ok ? (
                    <p>{b.text[0].toUpperCase() + b.text.slice(1)}</p>
                  ) : (
                    <Link className="font-bold underline underline-offset-4" to={whereTo(pid, d.n, b.to)}>
                      {b.do}
                    </Link>
                  )}
                  {b.how && <p className="text-muted-foreground">{b.how}</p>}
                </div>
              </li>
            ))}
          </ul>
        </Part>
      )}

      <Part id="topics" title="Потім обговорюєте разом" lead="По одній темі на екран. Кожна закінчується словами «домовились», «перевіримо» або «повернемось».">
        <Topics items={d.topics} />
      </Part>

      <Part id="work" title="Робочі екрани" lead="Їх можна відкрити будь-коли, черги немає.">
        <ul className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
          {work.map((w) => {
            const closed = d.n === 2 && !d.results_open && RESULTS.includes(w.block)
            return (
              <li key={w.to} className="flex flex-col gap-1 border-t border-border pt-3">
                <Link to={whereTo(pid, d.n, w.to)} className="w-fit font-bold underline underline-offset-4">
                  {w.title}
                </Link>
                {w.about && <p>{w.about}</p>}
                {w.fields.length > 0 && <p className="text-muted-foreground">Записуєте: {w.fields.map(small).join('; ')}</p>}
                {w.filled === false && <p className="text-muted-foreground">Ще порожньо.</p>}
                {closed && <p className="text-muted-foreground">Відкриється після твого прогнозу.</p>}
              </li>
            )
          })}
        </ul>
        {d.extra.maker_questions && d.extra.maker_questions.length > 0 && (
          <div className="flex flex-col gap-2">
            <h4 className="font-bold">Що запитати у виробника</h4>
            <ul className="list-disc pl-6">
              {d.extra.maker_questions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ul>
          </div>
        )}
      </Part>

      <Part id="minimum" title="Коли крок готовий" lead="Це найменше, з чим уже можна йти далі. Решта дозріє в роботі.">
        <ul className="flex flex-col gap-2">
          {d.minimum.map((m) => (
            <li key={m.text} className="flex">
              <Mark ok={m.ok} />
              <span>{m.text}</span>
            </li>
          ))}
        </ul>
      </Part>

      {!told(d) && (
        <Part id="after" title="Після зустрічі">
          <After d={d.after} />
        </Part>
      )}

      {d.deeper_list.length > 0 && (
        <Part id="deeper" title="Копнути глибше" lead="За бажанням. Крок готовий і без цього.">
          <ul className="flex flex-col gap-2">
            {d.deeper_list.map((x) => (
              <li key={x.id} className="flex">
                <Mark ok={x.done} />
                <span>{x.text}</span>
              </li>
            ))}
          </ul>
          {d.me.participant && (
            <Link to={whereTo(pid, d.n, `step:${d.n}/prepare?q=deeper`)} className="w-fit font-bold underline underline-offset-4">
              Відповісти на ці запитання
            </Link>
          )}
        </Part>
      )}
    </section>
  )
}

function Asked({ items, d, pid }: { items: Contents['questions']; d: StepView; pid: string }) {
  return (
    <ul className="flex flex-col gap-2">
      {items.map((q) => (
        <li key={q.id} className="flex">
          <Mark ok={q.done} />
          <span>
            {d.me.participant && q.can ? (
              <Link to={whereTo(pid, d.n, `step:${d.n}/prepare?q=${q.id}`)} className="underline decoration-1 underline-offset-4">
                {q.text}
              </Link>
            ) : (
              q.text
            )}
            {q.private && <span className="text-muted-foreground"> Відповідь бачиш лише ти.</span>}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function Topics({ items }: { items: Contents['topics'] }) {
  return (
    <ol className="flex flex-col gap-4">
      {items.map((t, i) => (
        <li key={t.id} className={cn('flex gap-3', t.point && 'border-l-4 border-foreground pl-4')}>
          <span aria-hidden className="w-6 shrink-0 font-serif text-xl leading-tight">
            {i + 1}
          </span>
          <div>
            <p>
              <span className="font-bold">{t.title}</span>
              {t.outcome && <span className="text-muted-foreground"> · {OUTCOME[t.outcome]}</span>}
            </p>
            <p>{t.ask}</p>
            {t.point && <p className="text-muted-foreground">Тут зупиняєтесь і вирішуєте{t.options.length ? `: ${t.options.join(', ')}` : ''}. Спершу кожен пише свою думку.</p>}
            {t.night && <p className="text-muted-foreground">Рішення відкладаєте до ранку, а тоді перечитуєте.</p>}
          </div>
        </li>
      ))}
    </ol>
  )
}

export function After({ d }: { d: Contents['after'] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[11rem_minmax(0,1fr)]">
      {[
        ['Поза Сонаром', d.out],
        ['Повернутися з цим', d.back],
        ['Досить, коли', d.enough],
        ['Почати вже зараз, бо це довго', d.early],
      ].map(([k, v]) =>
        v ? (
          <div key={k} className="contents">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="max-sm:mb-2">{v}</dd>
          </div>
        ) : null,
      )}
    </dl>
  )
}
