import { BudgetNote } from '@/components/BudgetNote'
import { useState, type FormEvent } from 'react'
import { ExternalLink, Search } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { formatDate, list, num, pick, str, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError, Spinner } from '@/components/states'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { EvidenceBadge } from '@/components/evidence'

function reliability(s: Loose): { label: string; cls: string; value?: string } {
  const raw = pick<unknown>(s, 'reliability', 'credibility', 'trust', 'reliability_score', 'rating')
  let level: 'high' | 'medium' | 'low' | undefined
  let value: string | undefined
  if (typeof raw === 'number') {
    const v = raw > 1 ? raw / (raw > 5 ? 100 : 5) : raw
    level = v >= 0.7 ? 'high' : v >= 0.4 ? 'medium' : 'low'
    value = String(raw)
  } else if (typeof raw === 'string') {
    const k = raw.toLowerCase()
    level = /high|висок|^a$/.test(k) ? 'high' : /med|серед|^b$/.test(k) ? 'medium' : 'low'
    value = raw
  } else if (raw && typeof raw === 'object') {
    const sc = num(raw, 'score', 'value')
    if (sc !== undefined) return reliability({ reliability: sc })
  }
  const map = {
    high: { label: 'висока надійність', cls: 'bg-[var(--ev-behavior-bg)] text-[var(--ev-behavior-fg)]' },
    medium: { label: 'середня надійність', cls: 'bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)]' },
    low: { label: 'низька надійність', cls: 'bg-destructive/10 text-destructive' },
  }
  return level ? { ...map[level], value } : { label: 'надійність не оцінено', cls: 'bg-muted text-muted-foreground' }
}

function SourceList({ sources }: { sources: Loose[] }) {
  return (
    <ul className="flex flex-col gap-3">
      {sources.map((s, i) => {
        const r = reliability(s)
        const url = str(s, 'url', 'link')
        return (
          <li key={i}>
            <Card>
              <CardContent className="flex flex-col gap-2 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className={`border-transparent ${r.cls}`} title={r.value ? `Оцінка: ${r.value}` : undefined}>
                    {r.label}
                    {r.value && <span className="tabular-nums"> · {r.value}</span>}
                  </Badge>
                  <EvidenceBadge level="hypothesis" />
                  {str(s, 'source_type', 'kind', 'type') && <Badge variant="muted">{str(s, 'source_type', 'kind', 'type')}</Badge>}
                </div>
                <h3 className="font-medium">
                  {url ? (
                    <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 hover:underline">
                      {str(s, 'title', 'name') ?? url} <ExternalLink className="size-3.5" aria-hidden />
                      <span className="sr-only">(відкриється в новій вкладці)</span>
                    </a>
                  ) : (
                    (str(s, 'title', 'name') ?? 'Джерело')
                  )}
                </h3>
                {url && <p className="truncate text-xs text-muted-foreground">{url}</p>}
                {str(s, 'snippet', 'summary', 'excerpt', 'text') && <p className="text-sm text-muted-foreground">{str(s, 'snippet', 'summary', 'excerpt', 'text')}</p>}
                {str(s, 'reliability_reason', 'reason', 'rationale') && <p className="text-xs text-muted-foreground">Чому така оцінка: {str(s, 'reliability_reason', 'reason', 'rationale')}</p>}
                {str(s, 'published_at', 'date', 'created_at') && <p className="text-xs text-muted-foreground">{formatDate(str(s, 'published_at', 'date', 'created_at'))}</p>}
              </CardContent>
            </Card>
          </li>
        )
      })}
    </ul>
  )
}

export function ResearchPage() {
  const { id, canEdit } = useProject()
  const saved = useApi(() => api.research(id), [id])
  const savedItems = list<Loose>(saved.data, 'sources')
  const [query, setQuery] = useState('')
  const [result, setResult] = useState<Loose>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      setResult(await api.search(id, query.trim()))
      saved.reload()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  const found = result ? list<Loose>(result, 'sources', 'results') : []

  return (
    <>
      <PageHeader
        title="Інтернет"
        description="Пошук контексту ринку з оцінкою надійності джерел. Дані з інтернету — окремий, найнижчий рівень доказів і не змішуються з голосом респондентів."
        method={
          <>
            <p>Моделі схильні переймати хибний знайдений текст (ClashEval, 2024), а сторінки можуть містити приховані інструкції. Тому текст сторінок очищується і подається моделі лише як дані.</p>
            <p>Факт вважається прийнятим лише за двох незалежних джерел.</p>
          </>
        }
      />
      {canEdit && (
        <form onSubmit={submit} role="search" aria-label="Пошук в інтернеті" className="mb-8 flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input aria-label="Пошуковий запит" className="pl-9" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Напр., ринок колгот в Україні 2026, середня ціна" />
          </div>
          <Button type="submit" disabled={pending || !query.trim()}>
            {pending ? 'Шукаємо…' : 'Шукати'}
          </Button>
        </form>
      )}
      {canEdit && <BudgetNote className="-mt-6 mb-6" />}
      <InlineError message={error} />
      {pending && <Spinner label="Шукаємо і оцінюємо джерела…" />}
      {result && (
        <Section title="Результати пошуку" description={str(result, 'summary', 'answer')} id="res-found-h">
          {found.length ? <SourceList sources={found} /> : <p className="text-sm text-muted-foreground">Джерел не знайдено.</p>}
        </Section>
      )}
      <Section title="Збережені джерела" id="res-saved-h">
        <DataState loading={saved.loading} error={saved.error} empty={savedItems.length === 0} onRetry={saved.reload} emptyTitle="Ще немає збережених джерел" emptyHint="Виконайте пошуковий запит вище.">
          <SourceList sources={savedItems} />
        </DataState>
      </Section>
    </>
  )
}
