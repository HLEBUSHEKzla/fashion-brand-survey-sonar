import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useLocation } from 'react-router-dom'
import { Select } from '@/components/ui/select'
import { BudgetNote } from '@/components/BudgetNote'
import { PlanForm } from './PlanForm'
import { useUnsaved } from '@/lib/useUnsaved'
import { CoverageMatrix, FindingActions, PlanVersions } from './AuditParts'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, list, num, pct, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'

interface Question {
  id: string
  text: string
  type?: string
  block?: string
  goals: string[]
}

function normalizeQuestions(plan: unknown): Question[] {
  const qs = [
    ...list<Loose>(pick(plan, 'questions', 'survey_questions') ?? []),
    ...list<Loose>(pick(pick(plan, 'survey') ?? {}, 'questions') ?? []),
    ...list<Loose>(pick(pick(plan, 'interview_guide', 'guide') ?? {}, 'questions') ?? []),
  ]
  const seen = new Set<string>()
  return qs
    .map((q, i) => ({
      id: str(q, 'id', 'code', 'key') ?? `q${i + 1}`,
      text: typeof q === 'string' ? q : (str(q, 'text', 'question', 'title', 'wording') ?? ''),
      type: str(q, 'type', 'kind'),
      block: str(q, 'block', 'section'),
      goals: arr<unknown>(q, 'goal_ids', 'goals', 'covers').map(textOf),
    }))
    .filter((q) => (seen.has(q.id) ? false : (seen.add(q.id), true)))
}

const SEVERITY: Record<string, { label: string; cls: string }> = {
  high: { label: 'висока', cls: 'border-destructive bg-transparent text-destructive' },
  critical: { label: 'критична', cls: 'border-destructive bg-transparent text-destructive' },
  medium: { label: 'середня', cls: 'bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)] border-transparent' },
  low: { label: 'низька', cls: 'bg-muted text-muted-foreground border-transparent' },
  info: { label: 'інфо', cls: 'bg-muted text-muted-foreground border-transparent' },
}

const FINDING_TYPES: Record<string, string> = {
  coverage: 'Покриття цілей',
  wording: 'Формулювання питання',
  bias: 'Упередження в питанні',
  scale: 'Шкала відповіді',
  guide: 'Гайд інтерв’ю',
  qas: 'Якість питання (QAS-99)',
  qas99: 'Якість питання (QAS-99)',
  quality: 'Якість питання',
  depth: 'Глибина гайду',
  sample: 'Достатність вибірки',
  sampling: 'Достатність вибірки',
}

export function PlanAuditPage() {
  const { id, canEdit } = useProject()
  const plan = useApi(() => api.plan(id), [id])
  const audit = useApi(() => api.audit(id), [id])
  const questions = useMemo(() => normalizeQuestions(plan.data), [plan.data])
  const goals = arr<unknown>(plan.data, 'goals', 'research_goals', 'objectives')
  const hypotheses = arr<Loose>(plan.data, 'hypotheses')
  const findings = list<Loose>(pick(audit.data, 'findings', 'issues', 'defects') ?? audit.data)
  const loc = useLocation()
  const [tab, setTab] = useState(loc.hash === '#brand-h' ? 'brand' : loc.hash === '#plan' ? 'plan' : 'audit')
  useEffect(() => {
    if (loc.hash === '#brand-h') setTab('brand')
    else if (loc.hash === '#plan') setTab('plan')
  }, [loc.hash, loc.key])
  const [msg, setMsg] = useState<string>()
  const [auditing, setAuditing] = useState(false)
  const [auditErr, setAuditErr] = useState<string>()
  const [findingFilter, setFindingFilter] = useState('open')
  const openCount = findings.filter((f) => (str(f, 'status') ?? 'open') === 'open').length
  const shownFindings = findings.filter((f) => findingFilter === 'all' || (str(f, 'status') ?? 'open') === findingFilter)
  async function runAudit() {
    setAuditing(true)
    setAuditErr(undefined)
    setMsg(undefined)
    try {
      const res = await api.runAudit(id)
      audit.setData(res)
      setMsg('Аудит виконано.')
    } catch (e) {
      setAuditErr((e as Error).message)
    } finally {
      setAuditing(false)
    }
  }
  const afterChange = (m: string) => {
    setMsg(m)
    plan.reload()
    audit.reload()
  }

  return (
    <>
      <PageHeader
        label="План і аудит"
        title="спершу *питання*, потім дані"
        description="Цілі дослідження, питання анкети й гайду, знахідки аудиту та змістова валідність (CVI)."
        method={
          <>
            <p>Аудит перевіряє покриття цілей, якість кожного питання (QAS-99), глибину гайду і достатність вибірки.</p>
            <p>Обмеження: LLM гірше за людей відрізняють хибні питання від добрих (Sturgis та ін.), тому аудит — ранній відсів, а не вирок. Перед запуском анкету перевіряють когнітивними інтерв’ю на 3–5 живих людях.</p>
            <p>CVI (Lynn 1986; Polit &amp; Beck 2006): експерти оцінюють релевантність питань 1–4; I-CVI = частка оцінок 3–4.</p>
          </>
        }
      />
      <div aria-live="polite">
        {msg && (
          <p role="status" className="mb-4 rounded-md bg-accent-soft px-4 py-2 text-sm text-primary">
            {msg}
          </p>
        )}
      </div>
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Розділи плану" className="flex-wrap">
          <TabsTrigger value="audit">Аудит{openCount ? ` (${openCount})` : ''}</TabsTrigger>
          <TabsTrigger value="plan">План</TabsTrigger>
          <TabsTrigger value="coverage">Покриття</TabsTrigger>
          <TabsTrigger value="versions">Версії</TabsTrigger>
          <TabsTrigger value="cvi">CVI</TabsTrigger>
          <TabsTrigger value="brand">ДНК бренду</TabsTrigger>
        </TabsList>

        <TabsContent value="audit">
          <Section title="Цілі дослідження" id="goals-h">
            {goals.length ? (
              <ul className="space-y-1.5">
                {goals.map((g, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="w-8 shrink-0 font-mono text-xs leading-6 text-muted-foreground">{str(g, 'id') ?? i + 1}</span>
                    <span>{textOf(g)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">Цілі ще не задано.</p>
            )}
          </Section>
          {hypotheses.length > 0 && (
            <Section title="Гіпотези команди" description="Аналітик розбирає дані «наосліп», не бачачи гіпотез; порівняння з ними — на екрані «Сигнали»." id="plan-hyp-h">
              <ul className="space-y-1.5">
                {hypotheses.map((h, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="w-8 shrink-0 font-mono text-xs leading-6 text-muted-foreground">{str(h, 'id') ?? `H${i + 1}`}</span>
                    <span>
                      {str(h, 'text')}
                      {str(h, 'goal_id') && <span className="ml-2 text-xs text-muted-foreground">ціль {str(h, 'goal_id')}</span>}
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
          <AuditSummary data={audit.data} />
          <Section
            title="Знахідки аудиту"
            description="Кожна знахідка — пропозиція, а не вирок. Прийми, відхили з причиною або заміни текст питання."
            id="findings-h"
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <div className="w-44">
                  <Select
                    value={findingFilter}
                    onValueChange={setFindingFilter}
                    ariaLabel="Фільтр знахідок за статусом"
                    options={[
                      { value: 'open', label: 'Відкриті' },
                      { value: 'accepted', label: 'Прийняті' },
                      { value: 'rejected', label: 'Відхилені' },
                      { value: 'all', label: 'Усі' },
                    ]}
                  />
                </div>
                {canEdit && (
                  <span className="flex flex-col items-end">
                    <Button variant="outline" onClick={runAudit} disabled={auditing}>
                      {auditing ? 'Перевіряємо…' : 'Запустити аудит'}
                    </Button>
                    <BudgetNote />
                  </span>
                )}
              </div>
            }
          >
            <InlineError message={auditErr} />
            <DataState
              loading={audit.loading}
              error={audit.error}
              empty={shownFindings.length === 0}
              onRetry={audit.reload}
              emptyTitle={findings.length ? 'У цьому фільтрі знахідок немає' : 'Знахідок немає'}
              emptyHint={findings.length ? 'Зміни фільтр.' : 'Аудит ще не запускався — кнопка «Запустити аудит» вище.'}
            >
              <div className="flex flex-col gap-3">
                {shownFindings.map((f, i) => {
                  const type = (str(f, 'kind', 'type', 'check', 'category') ?? '').toLowerCase()
                  const goalId = str(f, 'goal_id')
                  const quote = str(f, 'quote')
                  const source = str(f, 'source')
                  const sev = (str(f, 'severity', 'level', 'priority') ?? '').toLowerCase()
                  const qid = str(f, 'question_id', 'question', 'target')
                  const q = questions.find((x) => x.id === qid)
                  return (
                    <Card key={i}>
                      <CardContent className="flex flex-col gap-2 p-4">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="outline">{FINDING_TYPES[type] ?? (type || 'Знахідка')}</Badge>
                          {sev && <Badge className={SEVERITY[sev]?.cls ?? ''} variant="outline">серйозність: {SEVERITY[sev]?.label ?? sev}</Badge>}
                          {str(f, 'problem_code', 'code') && <Badge variant="muted" className="font-mono">{str(f, 'problem_code', 'code')}</Badge>}
                          {qid && <span className="font-mono text-xs text-muted-foreground">питання {qid}</span>}
                          {goalId && <span className="font-mono text-xs text-muted-foreground">ціль {goalId}</span>}
                          {source && <span className="ml-auto text-xs text-muted-foreground">{source === 'code' ? 'перевірка правилом' : source === 'model' ? 'перевірка моделлю' : source}</span>}
                        </div>
                        {q?.text && <p className="text-sm italic text-muted-foreground">«{q.text}»</p>}
                        {quote && !q?.text?.includes(quote) && (
                          <p className="text-sm">
                            <span className="font-medium">Фрагмент: </span>
                            <span className="italic text-muted-foreground">«{quote}»</span>
                          </p>
                        )}
                        {quote && q?.text?.includes(quote) && (
                          <p className="text-xs text-muted-foreground">
                            Проблемне місце: <mark className="rounded-sm bg-[var(--ev-signal-bg)] px-0.5 text-[var(--ev-signal-fg)]">{quote}</mark>
                          </p>
                        )}
                        <p className="text-sm">
                          <span className="font-medium">Проблема: </span>
                          {str(f, 'problem', 'issue', 'explanation', 'description', 'message') ?? '—'}
                        </p>
                        {str(f, 'suggestion', 'proposal', 'rewrite', 'fix', 'recommendation') && (
                          <p className="text-sm">
                            <span className="font-medium">Пропозиція: </span>
                            {str(f, 'suggestion', 'proposal', 'rewrite', 'fix', 'recommendation')}
                          </p>
                        )}
                        {canEdit && <FindingActions projectId={id} finding={f} questionText={q?.text} onDone={afterChange} />}
                        {!canEdit && str(f, 'status') && str(f, 'status') !== 'open' && <p className="text-xs text-muted-foreground">Статус: {str(f, 'status')}</p>}
                      </CardContent>
                    </Card>
                  )
                })}
              </div>
            </DataState>
          </Section>
        </TabsContent>

        <TabsContent value="cvi">
          <CviSection projectId={id} questions={questions} audit={audit.data} canEdit={canEdit} onSaved={audit.reload} />
        </TabsContent>

        <TabsContent value="plan" forceMount className="data-[state=inactive]:hidden">
          <DataState loading={plan.loading} error={plan.error} empty={false} onRetry={plan.reload}>
            <PlanForm projectId={id} plan={plan.data} canEdit={canEdit} onSaved={afterChange} />
          </DataState>
          {canEdit && (
            <details className="mt-10 rounded-lg border border-border p-4">
              <summary className="cursor-pointer text-sm font-medium">Редактор JSON — для досвідчених</summary>
              <PlanEditor projectId={id} plan={plan.data} onSaved={() => afterChange('План збережено.')} />
            </details>
          )}
        </TabsContent>

        <TabsContent value="coverage">
          <CoverageMatrix audit={audit.data} questions={questions} />
        </TabsContent>

        <TabsContent value="versions">
          <PlanVersions projectId={id} canEdit={canEdit} onRestored={afterChange} />
        </TabsContent>

        <TabsContent value="brand" forceMount className="data-[state=inactive]:hidden">
          <BrandEditor projectId={id} canEdit={canEdit} />
        </TabsContent>
      </Tabs>
    </>
  )
}

function AuditSummary({ data }: { data: unknown }) {
  if (!data || typeof data !== 'object') return null
  const coverage = pick<unknown>(data, 'coverage', 'coverage_matrix')
  const depth = num(data, 'depth_index', 'guide_depth', 'depth')
  const sample = pick<unknown>(data, 'sample', 'sampling', 'sample_adequacy')
  const gaps = arr<unknown>(coverage ?? {}, 'gaps', 'uncovered')
  const items: { label: string; value: string; note?: string }[] = []
  if (coverage !== undefined) {
    const share = num(coverage, 'share', 'ratio', 'covered_share')
    items.push({ label: 'Покриття цілей', value: share !== undefined ? pct(share) : gaps.length ? `${gaps.length} прогалин` : '—', note: gaps.length ? `Прогалини: ${gaps.map(textOf).join('; ')}` : undefined })
  }
  if (depth !== undefined) items.push({ label: 'Індекс глибини гайду', value: depth.toFixed(2) })
  if (sample !== undefined) items.push({ label: 'Вибірка', value: typeof sample === 'object' ? (str(sample, 'verdict', 'status', 'summary') ?? '—') : textOf(sample), note: typeof sample === 'object' ? str(sample, 'note', 'detail', 'explanation') : undefined })
  if (!items.length) return null
  return (
    <div className="mb-10 grid gap-4 sm:grid-cols-3">
      {items.map((it) => (
        <Card key={it.label}>
          <CardContent className="p-4">
            <p className="label-caps text-muted-foreground">{it.label}</p>
            <p className="mt-1 font-serif text-2xl font-semibold">{it.value}</p>
            {it.note && <p className="mt-1 text-xs text-muted-foreground">{it.note}</p>}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

function CviSection({ projectId, questions, audit, canEdit, onSaved }: { projectId: string; questions: Question[]; audit: unknown; canEdit: boolean; onSaved: () => void }) {
  const [expert, setExpert] = useState('')
  const [ratings, setRatings] = useState<Record<string, number>>({})
  const [msg, setMsg] = useState<string>()
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  const cvi = pick<Loose>(audit, 'cvi', 'content_validity') ?? {}
  const rows = list<Loose>(pick(cvi, 'items', 'questions', 'i_cvi') ?? [])
  const iCviMap = !Array.isArray(pick(cvi, 'i_cvi')) && typeof pick(cvi, 'i_cvi') === 'object' ? (pick<Loose>(cvi, 'i_cvi') ?? {}) : {}
  const tableRows = rows.length
    ? rows.map((r) => {
        const ratings = pick<unknown>(r, 'ratings')
        const passed = pick<unknown>(r, 'passed')
        return {
          id: str(r, 'question_id', 'id') ?? '?',
          icvi: num(r, 'i_cvi', 'icvi', 'value'),
          kappa: num(r, 'kappa_star', 'kappa'),
          ratings: Array.isArray(ratings) ? ratings.map(textOf).join(', ') : ratings && typeof ratings === 'object' ? Object.values(ratings as Loose).map(textOf).join(', ') : undefined,
          experts: num(r, 'experts', 'n_experts', 'n') ?? (Array.isArray(ratings) ? ratings.length : ratings && typeof ratings === 'object' ? Object.keys(ratings as Loose).length : undefined),
          verdict: typeof passed === 'boolean' ? (passed ? 'прийнятно' : 'переглянути') : str(r, 'verdict', 'status', 'decision'),
        }
      })
    : Object.entries(iCviMap).map(([qid, v]) => ({ id: qid, icvi: typeof v === 'number' ? v : num(v, 'i_cvi', 'value'), kappa: undefined as number | undefined, ratings: undefined as string | undefined, experts: undefined as number | undefined, verdict: undefined as string | undefined }))
  const experts = arr<unknown>(cvi, 'experts').map(textOf)
  const cviNote = str(cvi, 'note')
  const cviPassed = pick<unknown>(cvi, 'passed')
  const sCvi = num(cvi, 's_cvi_ave', 's_cvi', 'scvi_ave')

  async function submit(e: FormEvent) {
    e.preventDefault()
    const missing = questions.filter((q) => !ratings[q.id])
    if (!expert.trim()) return setError('Вкажи ім’я або код експерта')
    if (missing.length) return setError(`Оціни усі питання (бракує: ${missing.map((q) => q.id).join(', ')})`)
    setPending(true)
    setError(undefined)
    try {
      await api.submitCvi(projectId, expert.trim(), ratings)
      setMsg('Оцінку збережено. I-CVI перераховано.')
      setRatings({})
      onSaved()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      <Section
        title="I-CVI за питаннями"
        description={
          <>
            {sCvi !== undefined ? `S-CVI/Ave = ${sCvi.toFixed(2)} (норма ≥ 0,90)${typeof cviPassed === 'boolean' ? (cviPassed ? ' — пройдено.' : ' — не пройдено.') : '.'} ` : ''}
            {cviNote ?? 'I-CVI ≥ 0,78; S-CVI/Ave ≥ 0,90.'}
            {experts.length > 0 && <span className="block">Експерти ({experts.length}): {experts.join(', ')}</span>}
          </>
        }
        id="icvi-h"
      >
        {tableRows.length ? (
          <Table caption="Індекс змістової валідності за питаннями">
            <THead>
              <TR>
                <TH>Питання</TH>
                <TH>Оцінки</TH>
                <TH className="text-right">I-CVI</TH>
                <TH className="text-right">κ*</TH>
                <TH className="text-right">Експертів</TH>
                <TH>Висновок</TH>
              </TR>
            </THead>
            <TBody>
              {tableRows.map((r) => (
                <TR key={r.id}>
                  <TD>
                    <span className="font-mono text-xs">{r.id}</span>{' '}
                    <span className="text-muted-foreground">{questions.find((q) => q.id === r.id)?.text}</span>
                  </TD>
                  <TD className="tabular-nums text-muted-foreground">{r.ratings ?? '—'}</TD>
                  <TD className={`text-right tabular-nums ${r.icvi !== undefined && r.icvi < 0.78 ? 'text-destructive font-medium' : ''}`}>{r.icvi?.toFixed(2) ?? '—'}</TD>
                  <TD className="text-right tabular-nums">{r.kappa?.toFixed(2) ?? '—'}</TD>
                  <TD className="text-right tabular-nums">{r.experts ?? '—'}</TD>
                  <TD className="text-muted-foreground">{r.verdict ?? (r.icvi !== undefined ? (r.icvi >= 0.78 ? 'прийнятно' : 'переглянути') : '—')}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        ) : (
          <p className="text-sm text-muted-foreground">Ще немає жодної експертної оцінки.</p>
        )}
      </Section>
      {canEdit && (
        <Section title="Оцінка експерта" description="1 — нерелевантне, 2 — потребує значної переробки, 3 — релевантне з невеликими правками, 4 — дуже релевантне." id="cvi-form-h">
          {questions.length === 0 ? (
            <p className="text-sm text-muted-foreground">Немає питань для оцінки — спершу завантаж план.</p>
          ) : (
            <form onSubmit={submit} className="flex flex-col gap-4">
              <Field label="Експерт" htmlFor="expert" className="max-w-xs">
                <Input id="expert" value={expert} onChange={(e) => setExpert(e.target.value)} placeholder="Ім’я або код" />
              </Field>
              <div className="flex flex-col divide-y divide-border border-y border-border">
                {questions.map((q) => (
                  <fieldset key={q.id} className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between">
                    <legend className="sr-only">Оцінка питання {q.id}</legend>
                    <p className="text-sm" aria-hidden>
                      <span className="font-mono text-xs text-muted-foreground">{q.id}</span> {q.text}
                    </p>
                    <div className="flex shrink-0 gap-1" role="radiogroup" aria-label={`Оцінка питання ${q.id}: ${q.text}`}>
                      {[1, 2, 3, 4].map((v) => (
                        <label key={v} className={`flex size-9 cursor-pointer items-center justify-center rounded-md border text-sm focus-within:outline-2 focus-within:outline-ring ${ratings[q.id] === v ? 'border-primary bg-primary text-primary-foreground' : 'border-input hover:bg-muted'}`}>
                          <input type="radio" className="sr-only" name={`cvi-${q.id}`} value={v} checked={ratings[q.id] === v} onChange={() => setRatings((r) => ({ ...r, [q.id]: v }))} />
                          {v}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                ))}
              </div>
              <InlineError message={error} />
              {msg && (
                <p role="status" className="text-sm text-primary">
                  {msg}
                </p>
              )}
              <div>
                <Button type="submit" disabled={pending}>
                  {pending ? 'Зберігаємо…' : 'Зберегти оцінку'}
                </Button>
              </div>
            </form>
          )}
        </Section>
      )}
    </>
  )
}

function PlanEditor({ projectId, plan, onSaved }: { projectId: string; plan: unknown; onSaved: () => void }) {
  const [text, setText] = useState('')
  const [error, setError] = useState<string>()
  const [msg, setMsg] = useState<string>()
  const [pending, setPending] = useState(false)
  useEffect(() => {
    if (plan) setText(JSON.stringify(plan, null, 2))
  }, [plan])
  async function save() {
    setError(undefined)
    setMsg(undefined)
    let parsed: unknown
    try {
      parsed = JSON.parse(text)
    } catch {
      return setError('Некоректний JSON')
    }
    setPending(true)
    try {
      await api.savePlan(projectId, parsed)
      setMsg('План збережено. Запусти аудит повторно на вкладці «Аудит».')
      onSaved()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Section title="Редактор плану (JSON)" description="Цілі, питання анкети, гайд інтерв’ю, план вибірки. Після змін аудит запускається повторно." id="plan-editor-h">
      <Textarea aria-label="План у форматі JSON" value={text} onChange={(e) => setText(e.target.value)} className="min-h-[280px] font-mono text-xs" spellCheck={false} />
      <div className="mt-3 flex items-center gap-3">
        <Button onClick={save} disabled={pending}>
          {pending ? 'Зберігаємо…' : 'Зберегти план'}
        </Button>
        <InlineError message={error} />
        {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
      </div>
    </Section>
  )
}

function BrandEditor({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { project, reload } = useProject()
  const [dna, setDna] = useState('')
  const [goals, setGoals] = useState('')
  const [error, setError] = useState<string>()
  const [msg, setMsg] = useState<string>()
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState({ dna: '', goals: '' })
  useUnsaved(canEdit && (dna !== saved.dna || goals !== saved.goals))
  useEffect(() => {
    const d = project?.brand_dna
    const g = project?.research_goals
    const nextDna = typeof d === 'string' ? d : d ? JSON.stringify(d, null, 2) : ''
    const nextGoals = typeof g === 'string' ? g : Array.isArray(g) ? g.map(textOf).join('\n') : g ? JSON.stringify(g, null, 2) : ''
    setSaved({ dna: nextDna, goals: nextGoals })
    setDna(nextDna)
    setGoals(nextGoals)
  }, [project])
  async function save(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      await api.updateBrand(projectId, dna, goals)
      setMsg('Збережено.')
      await reload()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2" id="brand-h">ДНК бренду і цілі дослідження</CardTitle>
        <p className="text-sm text-muted-foreground">
          Призма Капферера: фізичність, характер, культура, стосунки, відображення, самообраз. Кожна грань — гіпотеза, яку дослідження має підтвердити або спростувати.
        </p>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} className="flex flex-col gap-4">
          <Field label="ДНК бренду" htmlFor="dna">
            <Textarea id="dna" value={dna} onChange={(e) => setDna(e.target.value)} className="min-h-[200px]" disabled={!canEdit} />
          </Field>
          <Field label="Цілі дослідження" htmlFor="rgoals" hint="Одна ціль на рядок.">
            <Textarea id="rgoals" value={goals} onChange={(e) => setGoals(e.target.value)} className="min-h-[120px]" disabled={!canEdit} />
          </Field>
          <InlineError message={error} />
          {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
          {canEdit && (
            <div>
              <Button type="submit" disabled={pending}>
                {pending ? 'Зберігаємо…' : 'Зберегти'}
              </Button>
            </div>
          )}
        </form>
      </CardContent>
    </Card>
  )
}
