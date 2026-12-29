import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { InlineError, Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { plural } from '@/lib/utils'
import { pathApi } from './api'
import { AnswerField, answered } from './AnswerField'
import type { Patch } from './AnswerField'
import { Grow, MainButton, ModelButton, More, Said, SaveNote, small, useAutosave, Trouble } from './bits'
import { Block, hasBlock } from './blocks'
import type { Answer, PrepareView, Question } from './types'

const BLANK: Answer = { text: '', value: null, unknown: false, sent: false, private: false, clarify: '' }

/** Підготовка наодинці: одне запитання на екран, зручно з телефона. */
export function PreparePage() {
  const { id } = useProject()
  const n = Number(useParams().n)
  const view = useApi(() => pathApi(id).prepare(n), [id, n])
  useTitle(view.data ? `Підготовка. ${view.data.title}` : undefined)
  if (view.error && !view.data) return <Trouble error={view.error} onRetry={view.reload} />
  if (!view.data) return <Spinner />
  return <Flow key={n} n={n} view={view.data} />
}

interface Part {
  title: string
  items: Question[]
  /** без неї надіслати не можна */
  needed: boolean
}

/** Не більше восьми запитань за раз: перша частина обов'язкова, решта за бажанням, запитання ведучого окремо. */
function partsOf(view: PrepareView): Part[] {
  const numbers = [...new Set(view.questions.filter((q) => !q.host).map((q) => q.part))].sort()
  const host = view.questions.filter((q) => q.host)
  const parts = numbers.map((k, i) => ({ title: view.parts[k] ?? (i ? `Частина ${i + 1}` : ''), items: view.questions.filter((q) => !q.host && q.part === k), needed: k === 1 }))
  if (!host.length) return parts
  if (parts.length === 1 && view.questions.length <= 8) return [{ ...parts[0], items: [...parts[0].items, ...host] }]
  return [...parts, { title: 'Для ведучого', items: host, needed: false }]
}

function Flow({ n, view: raw }: { n: number; view: PrepareView }) {
  const { id } = useProject()
  const api = pathApi(id)
  const parts = partsOf(raw)
  const view = { ...raw, questions: parts.flatMap((p) => p.items) }
  const [answers, setAnswers] = useState<Record<string, Answer | null>>(() => Object.fromEntries([...raw.questions, ...raw.deeper].map((q) => [q.id, q.answer])))
  const [params, setParams] = useSearchParams()
  const [opened] = useState(() => whereLeft(parts))
  const at = params.get('q') ?? opened
  const go = (q: string) => setParams({ q }, { replace: false })
  const { state, why, change, flush } = useAutosave<{ q: string; patch: Patch }>(({ q, patch }) => api.answer(n, q, patch), 700, (a, b) => a.q === b.q)
  const put = (key: string, patch: Patch) => {
    const asked = view.questions.find((x) => x.id === key)
    const had = answers[key] ?? { ...BLANK, private: !!asked?.private }
    // після «Не знаю» прогноз надсилають ще раз
    const next = { ...had, ...patch, unknown: patch.unknown ?? false, sent: had.sent && !(asked?.kind === 'forecast' && had.unknown) }
    setAnswers((a) => ({ ...a, [key]: next }))
    change({ q: key, patch: { text: next.text, value: next.value, unknown: next.unknown } })
  }
  const shared = { n, view, answers, put, flush, save: <SaveNote state={state} why={why} />, go }

  if (at === 'deeper' && view.deeper.length) return <Deeper {...shared} />
  if (at.startsWith('part-') && parts[Number(at.slice(5))]) return <Rest key={at} {...shared} parts={parts} next={Number(at.slice(5))} />
  const q = view.questions.find((x) => x.id === at)
  if (!q) return <Finish {...shared} setAnswers={setAnswers} />
  return <One key={q.id} {...shared} parts={parts} q={{ ...q, answer: answers[q.id] ?? null }} setAnswer={(a) => setAnswers((x) => ({ ...x, [q.id]: a }))} />
}

/** Де людина зупинилася. Кожна наступна частина починається з перепочинку, а не з запитання. */
function whereLeft(parts: Part[]): string {
  const all = parts.flatMap((p) => p.items)
  const empty = (q: Question) => !answered(q.answer)
  if (all.some((q) => q.answer?.sent) && !parts.some((p) => p.needed && p.items.some((q) => !q.host && empty(q)))) return 'end'
  const i = parts.findIndex((p) => p.items.some(empty))
  if (i < 0) return 'end'
  return i > 0 && parts[i].items.every(empty) ? `part-${i}` : parts[i].items.find(empty)!.id
}

interface Shared {
  n: number
  view: PrepareView
  answers: Record<string, Answer | null>
  put: (q: string, p: Patch) => void
  flush: () => Promise<unknown>
  save: ReactNode
  go: (q: string) => void
}

/** Перепочинок між частинами: видно, що збережено, і можна зупинитися без докорів. */
function Rest({ n, view, answers, parts, next, go }: Shared & { parts: Part[]; next: number }) {
  const { id } = useProject()
  const head = useRef<HTMLHeadingElement>(null)
  useEffect(() => head.current?.focus(), [])
  const part = parts[next]
  const left = parts.slice(0, next).flatMap((p) => p.items.filter((q) => p.needed && !answered(answers[q.id]))).length
  return (
    <div className="flex max-w-xl flex-col gap-8">
      <Link to={`/projects/${id}/steps/${n}`} className="w-fit text-muted-foreground underline underline-offset-4">
        {view.title}
      </Link>
      <h1 ref={head} tabIndex={-1} className="font-serif text-2xl outline-none sm:text-3xl">
        Тут можна перепочити
      </h1>
      <p className="text-lg">
        Відповіді збережено.{' '}
        {left > 0 && `Без відповіді лишилося ${left}, до них повернемося наприкінці. `}
        {part.needed ? '' : 'Далі запитання за бажанням.'}
      </p>
      <div className="flex flex-col items-start gap-4">
        <MainButton onClick={() => go(part.items[0].id)}>
          Далі: {small(part.title)}, {part.items.length} {plural(part.items.length, 'запитання', 'запитання', 'запитань')}
        </MainButton>
        {!part.needed && (
          <button type="button" className="min-h-11 cursor-pointer underline underline-offset-4" onClick={() => go('end')}>
            Перевірити й надіслати
          </button>
        )}
        <Link to={`/projects/${id}/steps/${n}`} className="flex min-h-11 items-center underline underline-offset-4">
          Продовжу пізніше
        </Link>
      </div>
    </div>
  )
}

function One({ n, view, answers, put: putAny, flush, save, go: open, parts, q, setAnswer }: Shared & { parts: Part[]; q: Question; setAnswer: (a: Answer) => void }) {
  const { id } = useProject()
  const [stamp, setStamp] = useState(0) // уривок із документа взято у це саме поле: показуємо його одразу
  const [error, setError] = useState('')
  const part = parts.findIndex((p) => p.items.some((x) => x.id === q.id))
  const items = parts[part].items
  const at = items.findIndex((x) => x.id === q.id)
  const put = (p: Patch) => putAny(q.id, p)
  const go = (i: number) => void flush().then(() => open(items[i]?.id ?? (i > 0 && parts[part + 1] ? `part-${part + 1}` : 'end')))
  const show = (opened: boolean) =>
    void flush()
      .then(() => pathApi(id).openAnswer(q.id, opened))
      .then((x) => setAnswer(x as Answer), (e: Error) => setError(e.message))
  const head = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!document.activeElement || document.activeElement === document.body) head.current?.focus()
  }, [])
  const a = q.answer
  return (
    <div className="flex max-w-xl flex-col gap-6">
      <p className="flex justify-between gap-4 text-muted-foreground">
        <Link to={`/projects/${id}/steps/${n}`} className="underline underline-offset-4">
          {view.title}
        </Link>
        <span className="text-right">
          {parts.length > 1 && `${parts[part].title}, `}
          {at + 1} з {items.length}
        </span>
      </p>
      <h1 ref={head} tabIndex={-1} id="question" className="font-serif text-2xl outline-none sm:text-3xl">
        {q.text}
      </h1>
      {q.private && (
        <p className="text-muted-foreground">
          {a && !a.private && a.sent ? 'Цю відповідь тепер бачать усі.' : 'Цю відповідь бачиш лише ти. На зустрічі вирішиш, чи її показати.'}{' '}
          {answered(a) && (
            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => show(!!a?.private)}>
              {a?.private ? 'Показати всім' : 'Знову закрити'}
            </button>
          )}
        </p>
      )}
      <InlineError message={error} />
      {q.secret && <p className="text-muted-foreground">Голоси таємні: на зустрічі видно, скільки «за», але не хто.</p>}
      {a?.unknown && <p>Тут твоє «Не знаю». Це теж відповідь, її обговорите разом.</p>}
      {a?.clarify && (
        <p className="border-l-4 border-foreground pl-4 text-lg">
          <span aria-hidden>☞ </span>
          {a.clarify}
        </p>
      )}
      {hasBlock(q.helper) && <Block name={q.helper} step={n} />}
      <AnswerField key={stamp} q={q} labelledBy="question" onChange={put} />
      {save}
      {/* на телефоні кнопки під великим пальцем */}
      <div className="flex items-center justify-between gap-4 max-sm:sticky max-sm:bottom-0 max-sm:-mx-4 max-sm:border-t max-sm:border-border max-sm:bg-background max-sm:px-4 max-sm:py-3">
        <button
          type="button"
          className="min-h-12 cursor-pointer underline underline-offset-4"
          onClick={() => {
            put({ unknown: true, text: '', value: null })
            go(at + 1)
          }}
        >
          Не знаю
        </button>
        <MainButton className="max-sm:w-auto" onClick={() => go(at + 1)}>
          Далі
        </MainButton>
      </div>
      <div className="flex flex-col gap-3">
        <More title="Навіщо це запитання">
          <p>{q.why}</p>
          {q.used_in && <p className="text-muted-foreground">Знадобиться тут: {q.used_in}</p>}
        </More>
        {(q.weak || q.strong) && (
          <More title="Слабка й сильна відповідь">
            {q.weak && <p>Слабка: «{q.weak}»</p>}
            {q.strong && <p>Сильна: «{q.strong}»</p>}
          </More>
        )}
        {part === 0 && at === 0 && (
          <Materials
            n={n}
            view={view}
            answers={answers}
            put={(key, p) => {
              putAny(key, p)
              if (key === q.id) setStamp((x) => x + 1)
            }}
          />
        )}
        {at > 0 && (
          <button type="button" className="min-h-12 w-fit cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => go(at - 1)}>
            Попереднє запитання
          </button>
        )}
      </div>
    </div>
  )
}

function Finish({ n, view, answers, setAnswers, put, flush, save, go }: Shared & { setAnswers: React.Dispatch<React.SetStateAction<Record<string, Answer | null>>> }) {
  const { id } = useProject()
  const api = pathApi(id)
  const nav = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const empty = view.questions.filter((q) => q.part === 1 && !q.host && !answered(answers[q.id]))
  const skipped = view.questions.filter((q) => (q.part !== 1 || q.host) && !answered(answers[q.id]))
  const sent = view.questions.some((q) => answers[q.id]?.sent)
  const fresh = unsent(view, answers)
  const asks = view.questions.filter((q) => answers[q.id]?.clarify)
  const wordy = view.questions.some((q) => ['text', 'list'].includes(q.kind) && !q.private && answers[q.id]?.text.trim())
  const jump = (q: { id: string }) => go(q.id)
  const send = () => {
    setBusy(true)
    setError('')
    flush()
      .then(() => api.sendAnswers(n))
      .then(
        () => nav(`/projects/${id}/steps/${n}`),
        (e: Error) => {
          setError(e.message)
          setBusy(false)
        },
      )
  }
  return (
    <div className="flex max-w-xl flex-col gap-8">
      <Link to={`/projects/${id}/steps/${n}`} className="w-fit text-muted-foreground underline underline-offset-4">
        {view.title}
      </Link>
      <h1 className="font-serif text-2xl sm:text-3xl">{empty.length ? 'Майже все' : !sent ? 'Можна надсилати' : fresh ? 'Є нові відповіді' : 'Твої відповіді надіслано'}</h1>
      {empty.length > 0 ? (
        <section className="flex flex-col gap-3">
          <p>Лишилося відповісти. Якщо відповіді немає, так і напиши: «Не знаю».</p>
          <Jumps items={empty} onGo={jump} />
        </section>
      ) : (
        <p className="text-lg">{sent && fresh ? `Команда ще не бачить ${fresh} ${plural(fresh, 'відповідь', 'відповіді', 'відповідей')}. Надішли, коли захочеш.` : sent ? 'Їх можна виправити будь-коли, зміни зберігаються одразу.' : 'Після цього ти побачиш відповіді інших, а вони — твої. Закриті лишаться закритими.'}</p>
      )}
      {asks.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-serif text-2xl">Уточни, якщо є що додати</h2>
          <ul className="flex flex-col gap-3">
            {asks.map((q) => (
              <li key={q.id}>
                <span aria-hidden>☞ </span>
                {answers[q.id]?.clarify}{' '}
                <button type="button" className="cursor-pointer font-bold underline underline-offset-4" onClick={() => jump(q)}>
                  Дописати
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <InlineError message={error} />
      {(!sent || empty.length > 0 || fresh > 0) && (
        <MainButton onClick={send} disabled={busy || empty.length > 0} className="w-fit">
          {busy ? 'Надсилаємо…' : sent ? 'Надіслати нові' : 'Надіслати відповіді'}
        </MainButton>
      )}
      {sent && !empty.length && !fresh && (
        <MainButton asChild className="w-fit">
          <Link to={`/projects/${id}/steps/${n}`}>До кроку</Link>
        </MainButton>
      )}
      {!sent && wordy && !asks.length && (
        <ModelButton
          price={0.01}
          doing="Шукає у твоїх відповідях розмиті місця. Закритих відповідей не читає."
          run={() =>
            flush()
              .then(() => api.clarify(n))
              .then((r) => {
                const { items } = r
                setAnswers((a) => ({ ...a, ...Object.fromEntries(items.map((i) => [i.question_id, { ...(a[i.question_id] ?? BLANK), clarify: i.ask }])) }))
                if (!items.length) setError('Розмитих місць не знайшлося.')
              })
          }
        >
          Перевірити, чи все зрозуміло
        </ModelButton>
      )}
      <div className="flex flex-col gap-4 border-t border-border pt-6">
        {skipped.length > 0 && (
          <More title={`Ще ${skipped.length} ${plural(skipped.length, 'коротке запитання', 'короткі запитання', 'коротких запитань')}, за бажанням`}>
            <Jumps items={skipped} onGo={jump} />
          </More>
        )}
        <More title="Переглянути відповіді">
          <Jumps items={view.questions} onGo={jump} />
        </More>
        <Materials n={n} view={view} put={put} answers={answers} />
        {view.deeper.length > 0 && (
          <button type="button" className="min-h-11 w-fit cursor-pointer font-bold underline underline-offset-4" onClick={() => go('deeper')}>
            Копнути глибше
          </button>
        )}
        {save}
      </div>
    </div>
  )
}

/** Скільки відповідей уже є, але команда їх ще не бачить. */
const unsent = (view: PrepareView, answers: Shared['answers']) => [...view.questions, ...view.deeper].filter((q) => answered(answers[q.id]) && !answers[q.id]!.sent).length

/** Необов'язкові картки. Вони не затримують крок, а на зустрічі лежать поруч як матеріал. */
function Deeper({ n, view, answers, put, flush, save, go }: Shared) {
  const { id } = useProject()
  const nav = useNavigate()
  const [error, setError] = useState('')
  const sent = !view.questions.some((q) => q.part === 1 && !q.host && !answers[q.id]?.sent)
  const send = () =>
    void flush()
      .then(() => pathApi(id).sendAnswers(n))
      .then(
        () => nav(`/projects/${id}/steps/${n}`),
        (e: Error) => setError(e.message),
      )
  return (
    <div className="flex max-w-xl flex-col gap-8">
      <Link to={`/projects/${id}/steps/${n}`} className="w-fit text-muted-foreground underline underline-offset-4">
        {view.title}
      </Link>
      <h1 className="font-serif text-2xl sm:text-3xl">Копнути глибше</h1>
      <p className="text-lg">Ці запитання необов’язкові. Пиши там, де є що сказати, решту пропускай.</p>
      {view.deeper.map((d) => (
        <Deep key={d.id} id={d.id} text={d.text} value={answers[d.id]?.text ?? ''} onChange={(text) => put(d.id, { text })} />
      ))}
      {save}
      <InlineError message={error} />
      {sent ? (
        <MainButton className="w-fit" disabled={!view.deeper.some((d) => answered(answers[d.id]) && !answers[d.id]!.sent)} onClick={send}>
          Показати команді
        </MainButton>
      ) : (
        <>
          <p className="text-muted-foreground">Команда побачить це разом з основними відповідями.</p>
          <MainButton className="w-fit" onClick={() => void flush().then(() => go(whereLeft(partsOf(withAnswers(view, answers)))))}>
            До основних запитань
          </MainButton>
        </>
      )}
    </div>
  )
}

const withAnswers = (view: PrepareView, answers: Shared['answers']): PrepareView => ({ ...view, questions: view.questions.map((q) => ({ ...q, answer: answers[q.id] ?? null })) })

function Jumps({ items, onGo }: { items: Question[]; onGo: (q: Question) => void }) {
  return (
    <ul className="flex flex-col gap-1">
      {items.map((q) => (
        <li key={q.id}>
          <button type="button" className="min-h-11 cursor-pointer text-left underline underline-offset-4" onClick={() => onGo(q)}>
            {q.text}
          </button>
        </li>
      ))}
    </ul>
  )
}

function Deep({ id, text, value, onChange }: { id: string; text: string; value: string; onChange: (v: string) => void }) {
  const [v, setV] = useState(value)
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id}>{text}</label>
      <Grow
        id={id}
        rows={2}
        className="min-h-20 text-base"
        value={v}
        onChange={(e) => {
          setV(e.target.value)
          onChange(e.target.value)
        }}
      />
    </div>
  )
}

/** Уже є документ із відповідями: Сонар показує, що до чого підходить, а підтверджує автор. */
function Materials({ n, view, put, answers }: { n: number; view: PrepareView; put: (q: string, p: Patch) => void; answers: Record<string, Answer | null> }) {
  const { id } = useProject()
  const [found, setFound] = useState<{ question_id: string; question: string; quote: string; answered: boolean }[] | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [used, setUsed] = useState<string[]>([])
  const known = new Set(view.questions.map((q) => q.id))
  return (
    <More fold title="У нас уже є документ із відповідями">
      <p className="text-muted-foreground">Презентація, нотатки, бриф: docx, pdf, md або txt. Нічого не запишеться, доки ти не підтвердиш.</p>
      <input type="file" accept=".docx,.pdf,.md,.txt" aria-label="Документ" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      {file && (
        <ModelButton
          price={0.05}
          doing="Читає документ і шукає в ньому відповіді на ці запитання."
          run={() =>
            pathApi(id)
              .file<{ matches: { question_id: string; question: string; quote: string; answered: boolean }[] }>(`/journey/steps/${n}/materials`, file)
              .then((r) => setFound(r.matches))
          }
        >
          Знайти відповіді
        </ModelButton>
      )}
      {found && !found.length && <p>Відповідей на ці запитання в документі немає.</p>}
      {found?.filter((m) => known.has(m.question_id)).map((m) => (
        <div key={m.question_id} className="flex flex-col gap-2">
          <p className="font-bold">{m.question}</p>
          <Said quote={m.quote} />
          {used.includes(m.question_id) ? (
            <p>Додано до твоєї відповіді</p>
          ) : (
            <Button
              size="sm"
              variant="outline"
              className="w-fit"
              onClick={() => {
                const had = answers[m.question_id]?.text.trim()
                put(m.question_id, { text: had ? `${had}\n${m.quote}` : m.quote })
                setUsed([...used, m.question_id])
              }}
            >
              {m.answered ? 'Дописати до відповіді' : 'Взяти як відповідь'}
            </Button>
          )}
        </div>
      ))}
    </More>
  )
}

