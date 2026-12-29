import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { InlineError, Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { cn } from '@/lib/utils'
import { pathApi } from './api'
import { Grow, Hints, Lines, MainButton, ModelButton, More, Said, small, Trouble } from './bits'
import { Block } from './blocks'
import { TRUST, whereTo } from './links'
import { SheetEditor } from './SheetEditor'
import { StartMeeting } from './StartMeeting'
import { OUTCOME, Topics } from './StepContents'
import type { Contents, Evidence, Meeting, Topic } from './types'

const EVERY = 4000

/** Спільний екран зустрічі: одна тема за раз, великим текстом. Другий учасник бачить ту саму тему в себе. */
export function MeetingPage() {
  const { id, canTake } = useProject()
  const n = Number(useParams().n)
  const api = pathApi(id)
  const [params, setParams] = useSearchParams()
  const q = useApi(() => api.meeting(n), [id, n])
  const step = useApi(() => api.step(n), [id, n])
  const [fresh, setFresh] = useState<Meeting | null>(null)
  const m = fresh ?? q.data
  useTitle(m ? `Зустріч ${n}. ${m.title}` : undefined)

  const wanted = params.get('topic')
  const started = (x: Meeting) => {
    setFresh(x)
    setParams({}, { replace: true })
  }
  // адреса на кшталт ?topic=t3.4 відкриває саме цю тему, а потім зникає
  useEffect(() => {
    if (!m || m.closed || !wanted) return
    const i = m.order.findIndex((t) => t.id === wanted)
    setParams({}, { replace: true })
    if (i >= 0 && i !== m.position && canTake) void api.move(n, i).then(setFresh)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m, wanted])

  const reload = useRef(() => {})
  reload.current = () => void api.meeting(n).then((x) => x && setFresh(x), () => {})
  useEffect(() => {
    const t = setInterval(() => !document.hidden && reload.current(), EVERY)
    return () => clearInterval(t)
  }, [])

  const status = (q.error as { status?: number } | undefined)?.status
  if (!m && status === 409) return <Locked n={n} text={q.error!.message} joins={!!step.data?.me.participant} topics={step.data?.topics ?? []} />
  if (q.error && !m && status !== 404) return <Trouble error={q.error} onRetry={q.reload} />
  if (q.loading && !m) return <Spinner />
  if (!m)
    return (
      <div className="flex max-w-2xl flex-col gap-6">
        <h1 className="display-1">Зустріч {n}</h1>
        <p className="text-lg text-muted-foreground">Відкрийте цей екран так, щоб його бачили всі. Тема за темою ви дійдете до спільного рішення.</p>
        {canTake && (
          <StartMeeting n={n} price={step.data?.meeting_price ?? 0} topic={wanted ?? undefined} onStarted={started}>
            Розпочати зустріч
          </StartMeeting>
        )}
        {step.data && (
          <section className="flex flex-col gap-4">
            <h2 className="font-serif text-2xl">Про що говоритимете</h2>
            <Topics items={step.data.topics} />
          </section>
        )}
      </div>
    )
  if (m.closed) return <Closed n={n} m={m} wanted={wanted} onStarted={started} />
  return <Room key={m.topic.id} n={n} m={m} show={setFresh} reload={() => reload.current()} />
}

/** Чужі відповіді відкриваються після власних. Екран каже це прямо, а не показує помилку. */
function Locked({ n, text, joins, topics }: { n: number; text: string; joins: boolean; topics: Contents['topics'] }) {
  const { id } = useProject()
  return (
    <div className="flex max-w-2xl flex-col items-start gap-6">
      <h1 className="display-1">{joins ? 'Спершу твої відповіді' : `Зустріч ${n}`}</h1>
      <p className="text-lg">{text}</p>
      {joins ? (
        <MainButton asChild>
          <Link to={whereTo(id, n, 'prepare')}>Відповісти</Link>
        </MainButton>
      ) : (
        <Link to={whereTo(id, n, 'step')} className="underline underline-offset-4">
          До кроку
        </Link>
      )}
      {topics.length > 0 && (
        <section className="flex flex-col gap-4">
          <h2 className="font-serif text-2xl">Про що говоритимете</h2>
          <Topics items={topics} />
        </section>
      )}
    </div>
  )
}

/** Зустріч завершено, але до будь-якої теми можна повернутися. Рішення й порівняння лишаються. */
function Closed({ n, m, wanted, onStarted }: { n: number; m: Meeting; wanted: string | null; onStarted: (m: Meeting) => void }) {
  const { id, canTake } = useProject()
  const open = m.order.find((t) => !t.outcome || t.outcome === 'later')
  const [pick, setPick] = useState(m.order.find((t) => t.id === wanted)?.id ?? open?.id ?? m.order[0].id)
  return (
    <div className="flex max-w-2xl flex-col gap-8">
      <header className="flex flex-col gap-3">
        <p className="label-caps text-muted-foreground">
          {n > 8 ? 'Крок' : 'Зустріч'} {n} · {m.title}
        </p>
        <h1 className="display-1">Зустріч завершено</h1>
        <p className="text-lg text-muted-foreground">Рішення записано. Якщо щось хочеться обговорити ще раз, обери тему: решта лишиться як є.</p>
      </header>
      <fieldset className="flex flex-col gap-1" disabled={!canTake}>
        <legend className="sr-only">Теми</legend>
        {m.order.map((t) => (
          <label key={t.id} className="flex min-h-11 cursor-pointer items-center gap-3">
            {canTake && <input type="radio" name="again" className="size-5 shrink-0 accent-foreground" checked={pick === t.id} onChange={() => setPick(t.id)} />}
            <span>
              {t.title}
              <span className="text-muted-foreground"> · {t.outcome ? OUTCOME[t.outcome] : 'ще не обговорили'}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {canTake && (
        <StartMeeting n={n} price={m.price} topic={pick} onStarted={onStarted}>
          Обговорити цю тему
        </StartMeeting>
      )}
      <Link to={whereTo(id, n, 'summary')} className="w-fit underline underline-offset-4">
        Підсумок зустрічі
      </Link>
    </div>
  )
}

function Room({ n, m, show, reload }: { n: number; m: Meeting; show: (m: Meeting) => void; reload: () => void }) {
  const { id, canTake } = useProject()
  const api = pathApi(id)
  const nav = useNavigate()
  const t = m.topic
  const [note, setNote] = useState<Loose | null>(null)
  const [error, setError] = useState('')
  const stops = t.stops ?? []
  const open = !t.opinions || t.opinions.open
  const last = m.position >= m.order.length - 1
  const head = useRef<HTMLHeadingElement>(null)
  useEffect(() => head.current?.focus(), [])
  const move = (i: number) => api.move(n, i).then(show, (e: Error) => setError(e.message))
  const close = () => api.closeMeeting(n).then(() => nav(`/projects/${id}/steps/${n}/summary`), (e: Error) => setError(e.message))
  const onDecided = (r: Loose) => {
    if (r.stops?.length) return reload() // рішення саме відкрило «стоп»: лишаємось на темі й показуємо його
    if (r.affected?.length || r.back) {
      setNote(r)
      reload()
    } else if (last) void close()
    else void move(m.position + 1)
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-8 text-xl">
      <header className="flex flex-col gap-4">
        <p className="flex flex-wrap justify-between gap-4 text-muted-foreground">
          <Link to={`/projects/${id}/steps/${n}`} className="underline underline-offset-4">
            {n > 8 ? 'Крок' : 'Зустріч'} {n}. {m.title}
          </Link>
          <span>
            тема {m.position + 1} з {m.order.length}
          </span>
        </p>
        <h1 ref={head} tabIndex={-1} className="font-serif text-3xl outline-none">
          {t.title}
        </h1>
        <p className="text-2xl">{t.ask}</p>
        {t.on_guess && <p className="text-base text-muted-foreground">Поки здогад: ця тема спирається на аудиторію, якої ви ще не перевірили. Вирішувати це не заважає, а коли аудиторія проясниться, Сонар нагадає перечитати.</p>}
      </header>

      <Answers t={t} />
      {canTake && (t.view?.changed || (t.view?.verdict === 'unknown' && t.view.note && m.price > 0)) && (
        <div className="text-base">
          <ModelButton price={m.price} doing="Порівнює те, що змінилося." run={() => api.startMeeting(n, t.id, true).then(show)}>
            Порівняти знову
          </ModelButton>
        </div>
      )}
      {t.view?.note && (
        <p className="flex gap-3 text-2xl">
          <span aria-hidden>☞</span>
          {t.view.note}
        </p>
      )}
      <Hints hints={t.hints.filter((h) => !stops.some((s) => s.code === h.code))} step={n} onDismiss={canTake ? (c, r) => api.dismiss(n, c, r, true).then(reload) : undefined} />

      {t.helper && <Block name={t.helper} step={n} topic={t} />}
      {t.sheet && <SheetEditor key={t.sheet.id} sheetKey={t.sheet.id} onSaved={reload} />}

      {!open ? (
        <Opinion key={t.id} n={n} t={t} onSent={reload} />
      ) : (
        <>
          {t.evidence && <Picture n={n} t={t} evidence={t.evidence} reload={reload} />}
          {stops.length > 0 && (
            <section className="flex flex-col gap-4 border-l-4 border-foreground pl-6">
              <h2 className="font-serif text-2xl">Спершу це</h2>
              <Hints hints={stops} step={n} onDismiss={canTake ? (c, r) => api.dismiss(n, c, r, true).then(reload) : undefined} />
            </section>
          )}
          {note ? <Changed note={note} n={n} onGo={() => (last ? void close() : void move(m.position + 1))} last={last} /> : canTake && <Decide n={n} t={t} onDecided={onDecided} last={last} />}
        </>
      )}
      <InlineError message={error} />

      {m.deeper.length > 0 && (
        <div className="text-base">
          <More title="Що ви написали в «Копнути глибше»">
            {m.deeper.map((d) => (
              <div key={d.question_id} className="flex flex-col gap-2">
                <p className="font-bold">{d.question}</p>
                {d.items.map((x, i) => (
                  <Said key={i} quote={x.text} who={x.who} />
                ))}
              </div>
            ))}
          </More>
        </div>
      )}

      <nav aria-label="Теми зустрічі" className="flex flex-col gap-3 border-t border-border pt-6 text-base">
        <More title="Усі теми">
          <ol className="flex flex-col gap-1">
            {m.order.map((x, i) => (
              <li key={x.id}>
                <button type="button" disabled={!canTake} aria-current={i === m.position ? 'step' : undefined} className={cn('min-h-11 cursor-pointer text-left underline underline-offset-4', i === m.position && 'font-bold no-underline')} onClick={() => void move(i)}>
                  {x.title}
                </button>
                {x.outcome && <span className="text-muted-foreground"> · {OUTCOME[x.outcome]}</span>}
              </li>
            ))}
          </ol>
        </More>
        {canTake && (
          <button type="button" className="min-h-11 w-fit cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => void close()}>
            Завершити зустріч зараз
          </button>
        )}
      </nav>
    </div>
  )
}

/** Відповіді поруч. Якщо розійшлися, видно ті самі слова, у яких це сталося. */
function Answers({ t }: { t: Topic }) {
  if (!t.answers.length) return null
  const v = t.view
  const differ = v?.verdict === 'differ'
  const alone = t.answers.flatMap((a) => a.items).find((x) => !x.unknown)?.who
  const words = v?.changed
    ? 'Після порівняння відповіді змінилися, тож старий висновок сховано.'
    : v && { differ: 'Тут ви відповіли по-різному.', agree: 'Тут ви кажете одне й те саме.', one: `Тут поки одна відповідь: ${alone ?? ''}. Послухайте й решту.`, solo: '', unknown: '' }[v.verdict]
  return (
    <section className="flex flex-col gap-6">
      {words && <p className="text-muted-foreground">{words}</p>}
      {t.answers.map((a) => (
        <div key={a.question_id} className="flex flex-col gap-3">
          {t.answers.length > 1 && <h2 className="text-muted-foreground">{a.question}</h2>}
          <div className={cn('grid gap-6', a.items.length > 1 && 'md:grid-cols-2')}>
            {a.items.map((x, i) => (
              <figure key={i} className="flex flex-col gap-2 border-t-2 border-foreground pt-3">
                <figcaption className="text-base text-muted-foreground">{x.who}</figcaption>
                <Lines text={x.unknown ? 'Не знаю' : x.text} />
              </figure>
            ))}
          </div>
        </div>
      ))}
      {(differ || v?.verdict === 'solo') && v!.quotes.length > 0 && (
        <div className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">{differ ? 'Де саме' : 'Подумай ще раз про ці слова'}</h2>
          <div className={cn('grid gap-3', differ && 'md:grid-cols-2')}>
            {v!.quotes.map((x, i) => (
              <Said key={i} quote={x.quote} who={differ ? x.who : undefined} />
            ))}
          </div>
        </div>
      )}
      {t.view && t.view.only_one.length > 0 && (
        <div className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">Це помітив лише хтось один</h2>
          {t.view.only_one.map((x, i) => (
            <Said key={i} quote={x.quote} who={x.who} />
          ))}
        </div>
      )}
    </section>
  )
}

function Options({ t, value, onChange, name }: { t: Topic; value: string; onChange: (v: string) => void; name: string }) {
  if (!t.options.length) return null
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="sr-only">Варіант</legend>
      {t.options.map((o) => (
        <label key={o.id} className="flex min-h-12 cursor-pointer items-center gap-3 rounded-md border-2 border-dashed border-input px-4 py-2 has-checked:border-solid has-checked:border-foreground has-focus-visible:outline-2 has-focus-visible:outline-ring">
          <input type="radio" name={name} className="size-5 accent-foreground" checked={value === o.id} onChange={() => onChange(o.id)} />
          {o.text}
        </label>
      ))}
    </fieldset>
  )
}

/** Точка рішення починається з власної думки. Чужі думки й докази відкриваються, коли написали всі. */
function Opinion({ n, t, onSent }: { n: number; t: Topic; onSent: () => void }) {
  const { id, canTake } = useProject()
  const mine = t.opinions!.mine as { text?: string; value?: { option?: string }; sent?: boolean } | null
  const [text, setText] = useState(mine?.text ?? '')
  const [option, setOption] = useState(mine?.value?.option ?? '')
  const [error, setError] = useState('')
  const waiting = t.opinions!.waiting
  if (mine?.sent)
    return (
      <section className="flex flex-col gap-3 rounded-lg border-2 border-border p-6">
        <h2 className="font-serif text-2xl">Твою думку записано</h2>
        <p role="status">Ще пишуть: {waiting.join(', ')}. Коли всі напишуть, відкриються думки й докази. Кожен пише у себе на телефоні.</p>
      </section>
    )
  return (
    <form
      className="flex flex-col gap-4 rounded-lg border-2 border-primary p-6"
      onSubmit={(e) => {
        e.preventDefault()
        pathApi(id).opinion(n, t.id, text, option).then(onSent, (x: Error) => setError(x.message))
      }}
    >
      <h2 className="font-serif text-2xl">Спершу кожен пише сам</h2>
      <p className="text-muted-foreground">Докази з’являться після цього: так вони не підкажуть відповідь. Чекаємо: {waiting.join(', ')}.</p>
      <Options t={t} name="mine" value={option} onChange={setOption} />
      <label htmlFor="opinion">Чому ти так думаєш?</label>
      <Grow id="opinion" rows={3} value={text} onChange={(e) => setText(e.target.value)} />
      <InlineError message={error} />
      <MainButton type="submit" disabled={!canTake || text.trim().length < 3} className="w-fit">
        Записати
      </MainButton>
    </form>
  )
}

function Picture({ n, t, evidence, reload }: { n: number; t: Topic; evidence: Evidence; reload: () => void }) {
  const { id, canTake } = useProject()
  const names = Object.fromEntries(t.options.map((o) => [o.id, o.text]))
  const side = (title: string, items: Evidence['for']) => (
    <div className="flex flex-col gap-4">
      <h2 className="font-serif text-2xl">{title}</h2>
      {!items.length && <p className="text-muted-foreground">Нічого не знайшлося.</p>}
      {items.map((x, i) => (
        <div key={i} className="flex flex-col gap-1">
          <p>
            <Point title={x.title} text={x.text} />
          </p>
          {x.level && (
            <p className="text-base text-muted-foreground">
              {TRUST[x.level]}
              {x.people ? ` · людей: ${x.people}` : ''}
              {x.only_words ? ' · поки лише слова' : ''}
            </p>
          )}
          {!!x.quotes?.length && (
            <div className="text-base">
              <More title="Що саме сказали">
                {x.quotes.map((y, k) => (
                  <Said key={k} quote={y.quote} who={y.who} />
                ))}
              </More>
            </div>
          )}
        </div>
      ))}
    </div>
  )
  return (
    <section className="flex flex-col gap-8">
      {t.opinions && t.opinions.items.length > 0 && (
        <div className="grid gap-6 md:grid-cols-2">
          {t.opinions.items.map((o, i) => (
            <figure key={i} className="flex flex-col gap-2 border-t-2 border-foreground pt-3">
              <figcaption className="text-base text-muted-foreground">
                {o.who}
                {o.option && names[o.option] ? `: ${names[o.option]}` : ''}
              </figcaption>
              <Lines text={o.text} />
            </figure>
          ))}
        </div>
      )}
      <div className="grid gap-8 md:grid-cols-2">
        {side('За', evidence.for)}
        {side('Проти', evidence.against)}
      </div>
      {evidence.margins.length > 0 && (
        <div className="flex flex-col gap-2">
          <h2 className="font-serif text-2xl">Скільки помилки це витримає</h2>
          {evidence.margins.map((x, i) => (
            <p key={i}>
              <Point title={x.title} text={x.text} />
            </p>
          ))}
        </div>
      )}
      {t.view?.objections && !t.view.objections.length && <p className="text-base text-muted-foreground">Сильних заперечень у ваших матеріалах не знайшлося. Це не доказ, що рішення правильне.</p>}
      {t.view?.objections?.length ? (
        <div className="flex flex-col gap-4">
          <h2 className="font-serif text-2xl">Заперечення</h2>
          {t.view.objections.map((o, i) => (
            <div key={i} className="flex flex-col gap-2">
              <p>{o.text}</p>
              {o.quote && <Said quote={o.quote} />}
            </div>
          ))}
        </div>
      ) : (
        canTake &&
        !t.view?.objections && (
          <div className="text-base">
            <ModelButton price={t.price} doing="Окрема модель шукає, чому це рішення може бути помилкою. Ваших думок вона не бачить." run={() => pathApi(id).objections(n, t.id).then(reload)}>
              Пошукати заперечення
            </ModelButton>
          </div>
        )
      )}
    </section>
  )
}

function Decide({ n, t, onDecided, last }: { n: number; t: Topic; onDecided: (r: Loose) => void; last: boolean }) {
  const { id } = useProject()
  const d = t.decision
  const [text, setText] = useState(d?.statement ?? '')
  const [option, setOption] = useState(d?.option ?? '')
  const [reason, setReason] = useState(d?.reason ?? '')
  const [ground, setGround] = useState('') // порожньо — підставу рахує сервер
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const send = (outcome: string) => {
    setBusy(true)
    setError('')
    pathApi(id)
      .decide(n, t.id, { outcome, statement: text, option, reason, ...(ground && { ground }) })
      .then(onDecided, (e: Error) => setError(e.message))
      .finally(() => setBusy(false))
  }
  const drafts = t.answers.flatMap((a) => a.items).filter((x) => !x.unknown && x.text.trim())
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        send('agreed')
      }}
    >
      {t.point && <Options t={t} name="final" value={option} onChange={setOption} />}
      <label htmlFor="agreed" className="font-serif text-2xl">
        Домовились так
      </label>
      {t.many && <p className="text-base text-muted-foreground">Кожне з нового рядка</p>}
      {t.night && <p className="text-base text-muted-foreground">Це рішення варто перечитати завтра вранці, перш ніж спиратися на нього.</p>}
      <Grow id="agreed" rows={3} className="text-xl" value={text} onChange={(e) => setText(e.target.value)} />
      {!text.trim() && drafts.length > 0 && !t.point && (
        <p className="flex flex-wrap gap-x-6 gap-y-2 text-base">
          <span className="text-muted-foreground">Взяти за основу:</span>
          {drafts.slice(0, 4).map((x, i) => (
            <button key={i} type="button" className="cursor-pointer underline underline-offset-4" onClick={() => setText(x.text)}>
              {x.who}
            </button>
          ))}
        </p>
      )}
      <label htmlFor="reason" className="text-base">
        Чому саме так{t.point ? '' : ' (за бажанням)'}
      </label>
      <Input id="reason" value={reason} onChange={(e) => setReason(e.target.value)} />
      <label className="flex flex-wrap items-center gap-3 text-base">
        <span className="text-muted-foreground">Це тримається на тому, що</span>
        <select className="min-h-11 rounded-md border border-input bg-background px-3" value={ground || t.ground} onChange={(e) => setGround(e.target.value)}>
          {t.grounds.map((g) => (
            <option key={g.id} value={g.id}>
              {g.label}
            </option>
          ))}
        </select>
      </label>
      <InlineError message={error} />
      <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
        <button type="button" disabled={busy} className="min-h-11 cursor-pointer underline underline-offset-4" title="Чекатиме на кроці, де без цього вже не можна" onClick={() => send('later')}>
          Повернемось
        </button>
        <button type="button" disabled={busy} className="min-h-11 cursor-pointer underline underline-offset-4" title="Стане припущенням, яке перевіримо в людей" onClick={() => send('check')}>
          Перевіримо
        </button>
        <MainButton type="submit" size="lg" disabled={busy} className="ml-auto max-sm:ml-0">
          {last ? 'Домовились, завершити' : 'Домовились'}
        </MainButton>
      </div>
      {t.many && t.decision === null && <p className="sr-only">Порожні рядки не зберігаються</p>}
    </form>
  )
}

/** Рішення змінило підставу інших. Нічого не переписуємо, лише показуємо, що переглянути. */
function Changed({ note, n, onGo, last }: { note: Loose; n: number; onGo: () => void; last: boolean }) {
  const { id } = useProject()
  return (
    <section role="status" className="flex flex-col gap-4 border-l-4 border-foreground pl-6">
      <h2 className="font-serif text-2xl">Записано</h2>
      {note.affected?.length > 0 && (
        <>
          <p>На цьому рішенні трималися інші. Перегляньте, чи вони ще ваші:</p>
          <ul className="list-disc pl-6">
            {note.affected.map((a: Loose, i: number) => (
              <li key={i}>
                <Link to={whereTo(id, n, a.topic_id ? `topic:${a.topic_id}` : `step:${a.step}`)} className="underline underline-offset-4">
                  {a.title ?? a.topic}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
      {note.back && (
        <p>
          Це рішення повертає вас на крок назад.{' '}
          <Link to={whereTo(id, n, `topic:${note.back}`)} className="font-bold underline underline-offset-4">
            До потрібної теми
          </Link>
        </p>
      )}
      {note.stays?.length > 0 && <p>Лишається чинним, бо на цю тему не спирається: {note.stays.map(small).join(', ')}.</p>}
      <Button className="w-fit" variant="outline" onClick={onGo}>
        {last ? 'Завершити зустріч' : 'Наступна тема'}
      </Button>
    </section>
  )
}

/** Продовження з малої літери читається через двокрапку, окреме речення — через крапку. */
function Point({ title, text }: { title: string; text: string }) {
  const goes = text[0] === text[0]?.toLowerCase() && text[0] !== text[0]?.toUpperCase()
  return (
    <>
      <b>{title + (goes ? ':' : '.')}</b> {text}
    </>
  )
}
