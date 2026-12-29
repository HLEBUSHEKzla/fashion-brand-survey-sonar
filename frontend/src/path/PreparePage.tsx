import { useEffect, useRef, useState } from 'react'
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
import { Grow, MainButton, ModelButton, More, Said, SaveNote, useAutosave, Trouble } from './bits'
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

function Flow({ n, view }: { n: number; view: PrepareView }) {
  const { id } = useProject()
  const api = pathApi(id)
  const [answers, setAnswers] = useState<Record<string, Answer | null>>(() => Object.fromEntries([...view.questions, ...view.deeper].map((q) => [q.id, q.answer])))
  const [params, setParams] = useSearchParams()
  const firstEmpty = view.questions.findIndex((q) => !answered(q.answer))
  const asked = params.get('q')
  const at = asked === 'end' ? view.questions.length : asked ? Math.max(0, view.questions.findIndex((q) => q.id === asked)) : firstEmpty === -1 ? view.questions.length : firstEmpty
  const go = (i: number) => setParams({ q: view.questions[i]?.id ?? 'end' }, { replace: false })
  const { state, change, flush } = useAutosave<{ q: string; patch: Patch }>(({ q, patch }) => api.answer(n, q, patch), 700, (a, b) => a.q === b.q)
  const put = (q: string, patch: Patch) => {
    const had = answers[q] ?? BLANK
    const next = { ...had, ...patch, unknown: patch.unknown ?? false }
    setAnswers((a) => ({ ...a, [q]: next }))
    change({ q, patch: { text: next.text, value: next.value, unknown: next.unknown } })
  }
  const q = view.questions[at]

  if (!q) return <Finish n={n} view={view} answers={answers} put={put} flush={flush} state={state} setAnswers={setAnswers} onBack={go} />
  return <One key={q.id} n={n} view={view} q={{ ...q, answer: answers[q.id] ?? null }} at={at} go={(i) => void flush().then(() => go(i))} put={(p) => put(q.id, p)} state={state} setAnswer={(a) => setAnswers((x) => ({ ...x, [q.id]: a }))} />
}

type SaveState = 'idle' | 'saving' | 'saved' | 'error'

function One({ n, view, q, at, go, put, state, setAnswer }: { n: number; view: PrepareView; q: Question; at: number; go: (i: number) => void; put: (p: Patch) => void; state: SaveState; setAnswer: (a: Answer) => void }) {
  const { id } = useProject()
  const head = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!document.activeElement || document.activeElement === document.body) head.current?.focus()
  }, [])
  const a = q.answer
  return (
    <div className="flex max-w-xl flex-col gap-6">
      <p className="flex justify-between text-muted-foreground">
        <Link to={`/projects/${id}/steps/${n}`} className="underline underline-offset-4">
          {view.title}
        </Link>
        <span>
          {at + 1} з {view.questions.length}
        </span>
      </p>
      <h1 ref={head} tabIndex={-1} id="question" className="font-serif text-2xl outline-none sm:text-3xl">
        {q.text}
      </h1>
      {q.private && (
        <p className="text-muted-foreground">
          {a && !a.private && a.sent ? 'Ти відкрив цю відповідь для всіх.' : 'Цю відповідь бачиш лише ти. На зустрічі сам вирішиш, чи її показати.'}{' '}
          {answered(a) && (
            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => void pathApi(id).openAnswer(q.id, !!a?.private).then((x) => setAnswer(x as Answer))}>
              {a?.private ? 'Показати всім' : 'Знову закрити'}
            </button>
          )}
        </p>
      )}
      {q.secret && <p className="text-muted-foreground">Голоси таємні: на зустрічі видно, скільки «за», але не хто.</p>}
      {a?.unknown && <p>Ти відповів «Не знаю». Це теж відповідь, її обговорите разом.</p>}
      {a?.clarify && (
        <p className="border-l-4 border-foreground pl-4 text-lg">
          <span aria-hidden>☞ </span>
          {a.clarify}
        </p>
      )}
      <AnswerField q={q} labelledBy="question" onChange={put} />
      <SaveNote state={state} />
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
        {at > 0 && (
          <button type="button" className="min-h-12 w-fit cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => go(at - 1)}>
            Попереднє запитання
          </button>
        )}
      </div>
    </div>
  )
}

interface FinishProps {
  n: number
  view: PrepareView
  answers: Record<string, Answer | null>
  setAnswers: React.Dispatch<React.SetStateAction<Record<string, Answer | null>>>
  put: (q: string, p: Patch) => void
  flush: () => Promise<unknown>
  state: SaveState
  onBack: (i: number) => void
}

function Finish({ n, view, answers, setAnswers, put, flush, state, onBack }: FinishProps) {
  const { id } = useProject()
  const api = pathApi(id)
  const nav = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const empty = view.questions.filter((q) => q.part === 1 && !q.host && !answered(answers[q.id]))
  const skipped = view.questions.filter((q) => (q.part !== 1 || q.host) && !answered(answers[q.id]))
  const sent = view.questions.some((q) => answers[q.id]?.sent)
  const asks = view.questions.filter((q) => answers[q.id]?.clarify)
  const wordy = view.questions.some((q) => ['text', 'list'].includes(q.kind) && !q.private && answers[q.id]?.text.trim())
  const jump = (q: { id: string }) => onBack(view.questions.findIndex((x) => x.id === q.id))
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
      <h1 className="font-serif text-2xl sm:text-3xl">{empty.length ? 'Майже все' : sent ? 'Твої відповіді надіслано' : 'Можна надсилати'}</h1>
      {empty.length > 0 ? (
        <section className="flex flex-col gap-3">
          <p>Лишилося відповісти. Якщо відповіді немає, так і напиши: «Не знаю».</p>
          <Jumps items={empty} onGo={jump} />
        </section>
      ) : (
        <p className="text-lg">{sent ? 'Їх можна виправити будь-коли, зміни зберігаються одразу.' : 'Після цього ти побачиш відповіді інших, а вони — твої. Закриті лишаться закритими.'}</p>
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
      {!(sent && !empty.length) && (
        <MainButton onClick={send} disabled={busy || empty.length > 0} className="w-fit">
          {busy ? 'Надсилаємо…' : 'Надіслати відповіді'}
        </MainButton>
      )}
      {sent && !empty.length && (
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
          <More title="Копнути глибше">
            <p className="text-muted-foreground">Ці запитання необов’язкові. До них добре повертатися, коли є настрій.</p>
            {view.deeper.map((d) => (
              <Deep key={d.id} id={d.id} text={d.text} value={answers[d.id]?.text ?? ''} onChange={(text) => put(d.id, { text })} />
            ))}
            <SaveNote state={state} />
          </More>
        )}
      </div>
    </div>
  )
}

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
    <More title="У нас уже є документ із відповідями">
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

