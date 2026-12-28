import { BudgetNote } from '@/components/BudgetNote'
import { Fragment, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { useGround } from '@/lib/theme'
import { arr, list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader } from '@/components/page'
import { InlineError, Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { FragmentLink, Quote } from '@/components/quote'

interface Turn {
  question: string
  answer: string
  citations: unknown[]
  insufficient: boolean
  faithfulness?: number
  unsupported: string[]
  at?: string
  respondentsFor?: number
  respondentsAgainst?: number
}

const REF_RE = /\[((?:F|f|frag|fragment|R|r)[-_:#]?[A-Za-z0-9_\-.]+|\d{1,6})\]/g

function withLinks(text: string): ReactNode[] {
  const out: ReactNode[] = []
  let last = 0
  for (const m of text.matchAll(REF_RE)) {
    const idx = m.index ?? 0
    if (idx > last) out.push(text.slice(last, idx))
    out.push(<FragmentLink key={idx} id={m[1]} />)
    last = idx + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

/** Модель виділяє підзаголовки зірочками, а пункти починає з дефіса. */
function formatted(text: string): ReactNode[] {
  return text
    .replace(/^- /gm, '• ')
    .split(/\*\*(.+?)\*\*/g)
    .map((part, i) => (i % 2 ? <strong key={i}>{withLinks(part)}</strong> : <Fragment key={i}>{withLinks(part)}</Fragment>))
}

function normalizeTurn(t: Loose): Turn {
  const answer = str(t, 'answer', 'response', 'text', 'content') ?? ''
  const insuff = pick(t, 'insufficient_evidence', 'insufficient_data', 'insufficient', 'not_enough_data')
  return {
    question: str(t, 'question', 'query', 'prompt') ?? '',
    answer,
    citations: arr(t, 'citations', 'sources', 'fragments', 'references', 'evidence'),
    insufficient: insuff === true || (typeof insuff === 'string' && insuff.length > 0) || /даних недостатньо|недостатньо даних/i.test(answer),
    respondentsFor: num(t, 'respondents_for'),
    respondentsAgainst: num(t, 'respondents_against'),
    faithfulness: num(t, 'faithfulness', 'faithfulness_score'),
    unsupported: arr<unknown>(t, 'unsupported_claims', 'unsupported').map(textOf).filter(Boolean),
    at: str(t, 'created_at', 'at'),
  }
}

export function ChatPage() {
  useGround('cobalt')
  const { id } = useProject()
  const hist = useApi(() => api.chatHistory(id), [id])
  const [turns, setTurns] = useState<Turn[]>([])
  const [q, setQ] = useState('')
  const [pending, setPending] = useState(false)
  const [asking, setAsking] = useState('')
  const busy = useRef(false)
  const [error, setError] = useState<string>()
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (hist.data) {
      const rows = list<Loose>(hist.data, 'messages', 'history')
        .slice()
        .sort((a, b) => (num(a, 'id') ?? 0) - (num(b, 'id') ?? 0))
      setTurns(rows.map(normalizeTurn).filter((t) => t.question || t.answer))
    }
  }, [hist.data])

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [turns.length, pending])

  async function ask(e?: FormEvent) {
    e?.preventDefault()
    const question = q.trim()
    // Enter спрацьовує і тоді, коли кнопка вимкнена: без цієї перевірки кожне натискання — ще один платний запит.
    if (!question || busy.current) return
    busy.current = true
    setAsking(question)
    setQ('')
    setPending(true)
    setError(undefined)
    try {
      const res = await api.ask(id, question)
      const t = normalizeTurn({ question, ...res })
      setTurns((x) => [...x, { ...t, question }])
    } catch (err) {
      setError((err as Error).message)
      setQ((cur) => cur || question)
    } finally {
      busy.current = false
      setAsking('')
      setPending(false)
    }
  }

  return (
    <>
      <PageHeader
        label="Чат"
        title="спитай у *людей*"
        description="Питання до знеособленого корпусу. Відповідь посилається на конкретні фрагменти; якщо даних бракує, система прямо так і каже."
        method={
          <>
            <p>Відповідь розбивається на твердження, і для кожного перевіряється, чи підтверджує його знайдений контекст (faithfulness за RAGAS). Непідтверджені твердження виділяються.</p>
            <p>Чат не вигадує: «даних недостатньо» — нормальна відповідь, коли корпус не містить відповіді.</p>
          </>
        }
      />
      <div className="flex flex-col gap-6" role="log" aria-live={hist.loading ? 'off' : 'polite'}>
        {hist.loading && !hist.data && <Spinner />}
        {turns.length === 0 && !hist.loading && !pending && <p className="text-sm text-muted-foreground">Спитай, наприклад: «Що казали про шви на п’ятці?»</p>}
        {turns.map((t, i) => (
          <Fragment key={i}>
            <div className="max-w-3xl border-t-2 border-primary pt-6 font-serif text-2xl italic">{t.question}</div>
            <article className="mb-8 max-w-3xl" aria-label={`Відповідь на: ${t.question}`}>
              {t.insufficient && (
                <p className="mb-4 font-bold">
                  Даних недостатньо для впевненої відповіді
                </p>
              )}
              <div className="whitespace-pre-wrap leading-relaxed">{formatted(t.answer)}</div>
              {t.unsupported.length > 0 && (
                <div className="mt-6">
                  <p className="mb-3 font-bold">Твердження без підтвердження в даних:</p>
                  <ul className="list-disc pl-5">
                    {t.unsupported.map((u, j) => (
                      <li key={j}>{u}</li>
                    ))}
                  </ul>
                </div>
              )}
              {t.citations.length > 0 && (
                <details className="mt-3">
                  <summary className="w-fit cursor-pointer font-bold underline decoration-2 underline-offset-8">Джерела: {t.citations.length}</summary>
                  <div className="mt-6 flex flex-col gap-6">
                    {t.citations.map((c, j) => (
                      <Quote key={j} q={c} tone="neutral" />
                    ))}
                  </div>
                </details>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                {t.respondentsFor !== undefined && <Badge variant="outline">за: {t.respondentsFor} респонд.</Badge>}
                {t.respondentsAgainst !== undefined && <Badge variant="outline">проти: {t.respondentsAgainst} респонд.</Badge>}
                {t.faithfulness !== undefined && (
                  <Badge variant="muted" title="Частка тверджень відповіді, підтверджених знайденими фрагментами (RAGAS)">
                    підтверджено даними {(t.faithfulness * (t.faithfulness <= 1 ? 100 : 1)).toFixed(0)}%
                  </Badge>
                )}
              </div>
            </article>
          </Fragment>
        ))}
        {pending && (
          <div className="max-w-3xl border-t-2 border-primary pt-6">
            <p className="font-serif text-2xl italic">{asking}</p>
            <Spinner label="Шукаємо у фрагментах…" />
          </div>
        )}
        <div ref={endRef} />
      </div>
      <form onSubmit={ask} className="sticky bottom-0 mt-8 flex flex-col gap-2 border-t border-border bg-background py-4">
        <label htmlFor="chat-q" className="sr-only">
          Питання до дослідження
        </label>
        <div className="flex items-end gap-4">
          <Textarea
            id="chat-q"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                void ask()
              }
            }}
            placeholder="Твоє питання… (Enter — надіслати, Shift+Enter — новий рядок)"
            className="min-h-16"
          />
          <Button type="submit" disabled={pending || !q.trim()} aria-label="Надіслати питання" >
            Спитати
          </Button>
        </div>
        <BudgetNote className="mt-1" />
        <InlineError message={error} />
      </form>
    </>
  )
}
