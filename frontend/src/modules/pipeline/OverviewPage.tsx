import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { RotateCcw } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { cn, formatDate, formatUsd, list, num, str, type Loose } from '@/lib/utils'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { BudgetNote } from '@/components/BudgetNote'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { PageHeader, Section } from '@/components/page'
import { ErrorState, InlineError, Spinner } from '@/components/states'
import { normalizePipeline, STATUS_LABELS, PIPELINE_STATUS, gateKind, describeResult, GATE_META, type Stage, type StageStatus, type GateOption } from './model'
import { DecisionForm } from './DecisionForm'
import { StartSteps } from './StartSteps'
import { BudgetCard } from './BudgetCard'
import { normalizeSignals } from '../analysis/model'
import { SignalCard } from '../analysis/SignalCard'

const TONE: Record<StageStatus, string> = {
  pending: 'text-muted-foreground',
  running: 'text-primary',
  done: 'text-foreground',
  failed: 'text-destructive',
  waiting: 'text-primary font-bold',
  skipped: 'text-muted-foreground',
}

export function OverviewPage() {
  const { id, project, canEdit } = useProject()
  const pipe = useApi(() => api.pipeline(id), [id])
  const resp = useApi(() => api.respondents(id), [id])
  const noData = !!resp.data && list(resp.data, 'respondents').length === 0
  const state = normalizePipeline(pipe.data)
  const [polling, setPolling] = useState(false)
  const [runError, setRunError] = useState<string>()
  const [starting, setStarting] = useState(false)
  const [tick, setTick] = useState(0)
  const [notice, setNotice] = useState<string>()
  const [canContinue, setCanContinue] = useState(false)
  const [resetStage, setResetStage] = useState<Stage | null>(null)
  const [confirmRun, setConfirmRun] = useState(false)
  const ticks = useRef(0)
  const [params, setParams] = useSearchParams()

  // Посилання «перезапустіть з етапу X» з інших екранів: ?reset=<key>
  useEffect(() => {
    const k = params.get('reset')
    if (!k || !state.stages.length || !canEdit) return
    const st = state.stages.find((s) => s.key === k)
    if (st) setResetStage(st)
    params.delete('reset')
    setParams(params, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params, state.stages.length, canEdit])

  // Опитування стану кожні 3 с, поки конвеєр працює.
  useEffect(() => {
    if (state.running && !polling) setPolling(true)
  }, [state.running, polling])

  useEffect(() => {
    if (!polling) return
    ticks.current = 0
    const t = setInterval(async () => {
      ticks.current += 1
      try {
        const raw = await api.pipeline(id)
        pipe.setData(raw)
        const st = normalizePipeline(raw)
        if (!st.running && ticks.current >= 1) {
          setPolling(false)
          setTick((x) => x + 1)
        }
      } catch {
        /* мережеві збої не зупиняють опитування */
      }
    }, 3000)
    return () => clearInterval(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [polling, id])

  async function run() {
    setStarting(true)
    setRunError(undefined)
    setNotice(undefined)
    setCanContinue(false)
    try {
      await api.runPipeline(id)
      setPolling(true)
      await pipe.reload()
    } catch (e) {
      setRunError((e as Error).message)
    } finally {
      setStarting(false)
    }
  }

  const done = state.stages.filter((s) => s.status === 'done').length
  const busy = state.running || polling
  const topStatus = (state.status ?? '').toLowerCase()
  const finished = topStatus === 'done' || topStatus === 'stopped'

  return (
    <>
      <PageHeader
        label="Огляд"
        title="де ти *зараз*"
        description={project?.description || 'Стан конвеєра, точки рішення людини і бюджет моделі.'}
        method={
          <>
            <p>Конвеєр іде етапами: аудит → дані → [рішення] → кодбук → [рішення] → кодування → надійність → теми й сигнали → скептик → [рішення] → альтернативи → [рішення] → друга хвиля.</p>
            <p>На точках рішення конвеєр зупиняється і чекає людину. Система підсвічує сигнали з доказами, але не вирішує за команду.</p>
          </>
        }
        actions={
          canEdit && (
            <div className="flex flex-col items-start gap-3">
              {state.gate && !busy ? (
                <Button asChild>
                  <a href="#gate-title">До рішення</a>
                </Button>
              ) : (
                <Button onClick={() => setConfirmRun(true)} disabled={starting || busy || finished || noData || !pipe.data}>
                  {busy ? 'Виконується…' : done > 0 ? 'Продовжити' : 'Запустити'}
                </Button>
              )}
              {finished ? (
                <p className="text-sm text-muted-foreground">
                  {topStatus === 'stopped' ? 'Команда зупинила конвеєр.' : 'Конвеєр завершено.'} Щоб перерахувати, перезапусти потрібний етап у списку нижче.
                </p>
              ) : noData ? (
                <p className="text-sm text-muted-foreground">Спершу додай дані: без них аналіз не почнеться.</p>
              ) : (
                !state.gate && <BudgetNote />
              )}
            </div>
          )
        }
      />


      <div aria-live="polite">
        <InlineError message={runError} />
        {notice && (
          <div role="status" className="mb-10 flex flex-wrap items-center justify-between gap-4 rounded-md bg-accent-soft px-6 py-4">
            <p>{notice}</p>
            {canContinue && !busy && (
              <Button onClick={() => setConfirmRun(true)}>Продовжити</Button>
            )}
          </div>
        )}
      </div>

      <StartSteps
        force={params.get('start') === '1'}
        pipelineStarted={state.stages.some((s) => s.status !== 'pending') || (topStatus !== '' && topStatus !== 'idle')}
        onRun={() => setConfirmRun(true)}
      />

      {state.gate && !busy && (
        <GateBanner
          projectId={id}
          gate={state.gate.gate}
          title={state.gate.title}
          question={state.gate.question}
          options={state.gate.options}
          canEdit={canEdit}
          onDone={(choice) => {
            setCanContinue(choice !== 'stop')
            setNotice(choice === 'stop' ? 'Рішення записано в журнал. Конвеєр зупинено.' : choice === 'rebuild' ? 'Рішення записано. Далі кодбук буде побудовано заново.' : 'Рішення записано в журнал. Можна йти далі.')
            void pipe.reload()
          }}
        />
      )}

      <div className="grid gap-8 gap-12 2xl:grid-cols-[minmax(0,1fr)_420px]">
        <Section
          title="Конвеєр"
          description={
            <>
              {topStatus && <Badge variant={topStatus === 'failed' ? 'destructive' : topStatus === 'done' ? 'accent' : 'muted'} className="mr-2">{PIPELINE_STATUS[topStatus] ?? topStatus}</Badge>}
              {done} з {state.stages.length} етапів завершено{polling ? ' · стан оновлюється кожні 3 с' : ''}
            </>
          }
          id="pipeline-h"
        >
          {pipe.loading && !pipe.data ? (
            <Spinner />
          ) : pipe.error && !pipe.data ? (
            <ErrorState error={pipe.error} onRetry={pipe.reload} />
          ) : (
            <ol className="flex flex-col border-b border-border" aria-label="Етапи конвеєра">
              {state.stages.map((s, i) => (
                <StageRow key={s.key} s={s} number={i + 1} canReset={canEdit && !busy && s.status !== 'pending'} onReset={() => setResetStage(s)} />
              ))}
            </ol>
          )}
          {state.message && (
            <p role="alert" className="mt-3 text-sm text-destructive">
              {state.message}
            </p>
          )}
        </Section>
        <div className="flex min-w-0 flex-col gap-6">
          <BudgetCard refreshKey={tick} />
        </div>
      </div>

      <TopSignals projectId={id} refreshKey={tick} />

      {confirmRun && <RunConfirm projectId={id} onClose={() => setConfirmRun(false)} onConfirm={run} />}
      {resetStage && (
        <ResetDialog
          projectId={id}
          stage={resetStage}
          onClose={() => setResetStage(null)}
          onDone={() => {
            setNotice(`Етап «${resetStage.label}» і наступні скинуто. Можна запускати.`)
            setCanContinue(true)
            setResetStage(null)
            void pipe.reload()
          }}
        />
      )}
    </>
  )
}

function StageRow({ s, number, canReset, onReset }: { s: Stage; number: number; canReset: boolean; onReset: () => void }) {
  const summary = describeResult(s.result)
  const gateMeta = s.gate ? GATE_META[gateKind(s.gate) ?? ''] : undefined
  return (
    <li className="flex gap-6 border-t border-border py-4">
      <span className={cn('w-8 shrink-0 font-serif text-2xl italic', TONE[s.status])} aria-hidden>
        {number}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="font-medium">{s.label}</span>
          <span className={cn('text-sm', TONE[s.status])}>{STATUS_LABELS[s.status]}</span>
          {gateMeta && (
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              далі рішення: {gateMeta.title.toLowerCase()}
            </span>
          )}
        </div>
        {summary && <p className="mt-0.5 text-sm text-muted-foreground">{summary}</p>}
        {s.finishedAt && s.status === 'done' && <p className="text-xs text-muted-foreground">завершено {formatDate(s.finishedAt)}</p>}
        {s.detail && <p className="mt-0.5 text-sm text-muted-foreground">{s.detail}</p>}
        {s.error && (
          <p className="mt-0.5 flex items-center gap-1 text-sm text-destructive">
            {s.error}
          </p>
        )}
      </div>
      {canReset && (
        <Button variant="ghost" size="icon" className="shrink-0 text-muted-foreground" onClick={onReset} aria-label={`Перезапустити з етапу «${s.label}»`} title="Перезапустити з цього етапу">
          <RotateCcw aria-hidden />
        </Button>
      )}
    </li>
  )
}

function RunConfirm({ projectId, onClose, onConfirm }: { projectId: string; onClose: () => void; onConfirm: () => Promise<void> }) {
  const est = useApi(() => api.estimate(projectId), [projectId])
  const d = est.data
  const low = num(d, 'low_usd')
  const high = num(d, 'high_usd')
  const left = num(d, 'remaining_usd')
  const over = high !== undefined && left !== undefined && high > left
  return (
    <ConfirmDialog
      title="Запустити конвеєр?"
      description="Виконаються етапи до наступної точки рішення. Кожен виклик моделі витрачає бюджет Claude API."
      confirmLabel="Запустити"
      onConfirm={onConfirm}
      onClose={onClose}
    >
      <div className="rounded-md border border-border p-3 text-sm" aria-live="polite">
        {est.loading ? (
          <p className="text-muted-foreground">Оцінюємо вартість…</p>
        ) : est.error ? (
          <p className="text-muted-foreground">Оцінку вартості отримати не вдалося ({est.error.message}). Запуск усе одно обмежений лімітом на прогін.</p>
        ) : (
          <>
            <p>
              Орієнтовна вартість: <span className="font-semibold tabular-nums">{formatUsd(low)} – {formatUsd(high)}</span>
              {num(d, 'tokens') !== undefined && <span className="text-muted-foreground"> · ≈{num(d, 'tokens')?.toLocaleString('uk-UA')} токенів</span>}
            </p>
            {left !== undefined && <p className="text-muted-foreground">Залишок бюджету: {formatUsd(left)}</p>}
            {over && <p className="mt-1 text-destructive">Верхня оцінка більша за залишок: прогін може зупинитися на ліміті.</p>}
            {str(d, 'note') && <p className="mt-1 text-xs text-muted-foreground">{str(d, 'note')}</p>}
          </>
        )}
      </div>
    </ConfirmDialog>
  )
}

function ResetDialog({ projectId, stage, onClose, onDone }: { projectId: string; stage: Stage; onClose: () => void; onDone: () => void }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  async function confirm() {
    setPending(true)
    setError(undefined)
    try {
      await api.resetPipeline(projectId, stage.key)
      onDone()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Перезапустити з етапу «{stage.label}»?</DialogTitle>
          <DialogDescription>Результати цього і всіх наступних етапів буде перераховано при наступному запуску (це витрачає бюджет). Журнал рішень зберігається, але старі рішення по цих етапах доведеться ухвалити знову.</DialogDescription>
        </DialogHeader>
        <InlineError message={error} />
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Скасувати
          </Button>
          <Button onClick={confirm} disabled={pending}>
            {pending ? 'Скидаємо…' : 'Перезапустити'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function GateBanner({ projectId, gate, title, question, options, canEdit, onDone }: { projectId: string; gate: string; title: string; question?: string; options: GateOption[]; canEdit: boolean; onDone: (choice: string) => void }) {
  const kind = gateKind(gate)
  const alts = useApi(() => api.alternatives(projectId), [projectId, gate], { enabled: kind === 'alternative' })
  let opts = options
  if (kind === 'alternative') {
    const altList = list<Loose>(alts.data, 'alternatives')
    const titleOf = (k: string) => {
      const a = altList.find((x) => str(x, 'key') === k)
      return a ? `${k}: ${str(a, 'title', 'name') ?? ''}` : `Альтернатива ${k}`
    }
    const base = options.length ? options.map((o) => o.value) : [...altList.map((a) => str(a, 'key') ?? ''), 'all'].filter(Boolean)
    opts = base.map((v) => ({ value: v, label: v === 'all' ? 'Усі три — перевірити в другій хвилі' : /^[A-Z]$/.test(v) ? titleOf(v) : v }))
  }
  const linkTo = kind === 'codebook' ? 'codebook' : kind === 'signals' ? 'signals' : kind === 'alternative' ? 'alternatives' : kind === 'data' ? 'data' : kind === 'plan' ? 'plan' : undefined
  return (
    <Card className="dark plate mb-16 border-transparent" role="region" aria-labelledby="gate-title">
      <CardHeader>
        <CardTitle as="h2" id="gate-title" className="scroll-mt-32">
          Потрібне рішення людини: {title}
        </CardTitle>
        {question && <CardDescription className="text-foreground">{question}</CardDescription>}
        {linkTo && (
          <Link to={`/projects/${projectId}/${linkTo}`} className="inline-flex w-fit items-center gap-1 text-sm text-primary hover:underline">
            Переглянути матеріали
          </Link>
        )}
      </CardHeader>
      <CardContent>
        {canEdit ? (
          <DecisionForm projectId={projectId} gate={gate} options={opts} onDone={onDone} />
        ) : (
          <p className="text-sm text-muted-foreground">Рішення може ухвалити аналітик або власник проєкту.</p>
        )}
      </CardContent>
    </Card>
  )
}

function TopSignals({ projectId, refreshKey }: { projectId: string; refreshKey: unknown }) {
  const sig = useApi(() => api.signals(projectId), [projectId, refreshKey])
  const items = normalizeSignals(sig.data)
    .slice()
    .sort((a, b) => Number(b.level ?? 0) - Number(a.level ?? 0) || (b.respondents ?? 0) - (a.respondents ?? 0))
    .slice(0, 3)
  return (
    <Section
      title="Головні сигнали"
      description="Три сигнали з найвищим рівнем доказовості й найширшою підтримкою. Вердикт скептика — біля кожного."
      id="top-signals-h"
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to={`/projects/${projectId}/signals`}>
            Усі сигнали
          </Link>
        </Button>
      }
    >
      {sig.loading && !sig.data ? (
        <Spinner />
      ) : items.length === 0 ? (
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          Ще немає сигналів — запусти конвеєр.
        </p>
      ) : (
        <div className="grid gap-8 xl:grid-cols-3">
          {items.map((s) => (
            <SignalCard key={s.id} s={s} compact />
          ))}
        </div>
      )}
    </Section>
  )
}
