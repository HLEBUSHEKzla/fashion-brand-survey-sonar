import { BudgetNote } from '@/components/BudgetNote'
import { Fragment, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { AlertTriangle, Send } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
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
  const { id } = useProject()
  const hist = useApi(() => api.chatHistory(id), [id])
  const [turns, setTurns] = useState<Turn[]>([])
  const [q, setQ] = useState('')
  const [pending, setPending] = useState(false)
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
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [turns.length, pending])

  async function ask(e?: FormEvent) {
    e?.preventDefault()
    const question = q.trim()
    if (!question) return
    setPending(true)
    setError(undefined)
    try {
      const res = await api.ask(id, question)
      const t = normalizeTurn({ question, ...res })
      setTurns((x) => [...x, { ...t, question }])
      setQ('')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      <PageHeader
        title="Чат з дослідженням"
        description="Питання до знеособленого корпусу. Відповідь посилається на конкретні фрагменти; якщо даних бракує, система прямо так і каже."
        method={
          <>
            <p>Відповідь розбивається на твердження, і для кожного перевіряється, чи підтверджує його знайдений контекст (faithfulness за RAGAS). Непідтверджені твердження виділяються.</p>
            <p>Чат не вигадує: «даних недостатньо» — нормальна відповідь, коли корпус не містить відповіді.</p>
          </>
        }
      />
      <div className="flex flex-col gap-6" aria-live="polite">
        {hist.loading && !hist.data && <Spinner />}
        {turns.length === 0 && !hist.loading && <p className="text-sm text-muted-foreground">Спитайте, наприклад: «Що казали про шви на п’ятці?»</p>}
        {turns.map((t, i) => (
          <Fragment key={i}>
            <div className="ml-auto max-w-[80%] rounded-lg bg-accent-soft px-4 py-3 text-sm">{t.question}</div>
            <article className="max-w-[90%] rounded-lg border border-border bg-card px-5 py-4" aria-label={`Відповідь на: ${t.question}`}>
              {t.insufficient && (
                <p className="mb-3 flex items-center gap-2 rounded-md bg-[var(--ev-signal-bg)] px-3 py-2 text-sm font-medium text-[var(--ev-signal-fg)]">
                  <AlertTriangle className="size-4" aria-hidden /> Даних недостатньо для впевненої відповіді
                </p>
              )}
              <div className="whitespace-pre-wrap leading-relaxed">{withLinks(t.answer)}</div>
              {t.unsupported.length > 0 && (
                <div className="mt-3 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm">
                  <p className="mb-1 font-medium text-destructive">Твердження без підтвердження в даних:</p>
                  <ul className="list-disc pl-5">
                    {t.unsupported.map((u, j) => (
                      <li key={j}>{u}</li>
                    ))}
                  </ul>
                </div>
              )}
              {t.citations.length > 0 && (
                <details className="mt-3">
                  <summary className="cursor-pointer text-sm font-medium text-primary">Джерела: {t.citations.length}</summary>
                  <div className="mt-2 flex flex-col gap-2">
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
                    faithfulness {(t.faithfulness * (t.faithfulness <= 1 ? 100 : 1)).toFixed(0)}%
                  </Badge>
                )}
              </div>
            </article>
          </Fragment>
        ))}
        {pending && <Spinner label="Шукаємо у фрагментах…" />}
        <div ref={endRef} />
      </div>
      <form onSubmit={ask} className="sticky bottom-0 mt-8 flex flex-col gap-2 border-t border-border bg-background py-4">
        <label htmlFor="chat-q" className="sr-only">
          Питання до дослідження
        </label>
        <div className="flex gap-2">
          <Textarea
            id="chat-q"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                void ask()
              }
            }}
            placeholder="Ваше питання… (Enter — надіслати, Shift+Enter — новий рядок)"
            className="min-h-[52px]"
          />
          <Button type="submit" disabled={pending || !q.trim()} aria-label="Надіслати питання" className="h-auto">
            <Send aria-hidden />
          </Button>
        </div>
        <BudgetNote className="mt-1" />
        <InlineError message={error} />
      </form>
    </>
  )
}
