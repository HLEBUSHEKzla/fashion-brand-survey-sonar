import { useState, type FormEvent } from 'react'
import { ExternalLink, Pencil, Trash2 } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { BudgetNote } from '@/components/BudgetNote'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, cn, list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { AutoView } from '@/components/AutoView'

const TIERS = [
  { value: 'mass', label: 'Масовий (mass)' },
  { value: 'niche', label: 'Нішевий (niche)' },
  { value: 'mid', label: 'Середній (mid)' },
  { value: 'premium', label: 'Преміум (premium)' },
  { value: 'luxury', label: 'Люкс (luxury)' },
]
const TIER_LABEL: Record<string, string> = { mass: 'масовий', mid: 'середній', niche: 'нішевий', premium: 'преміум', luxury: 'люкс' }

export function CompetitorsPage() {
  const { id, canEdit } = useProject()
  const comps = useApi(() => api.competitors(id), [id])
  const items = list<Loose>(comps.data, 'competitors')
  const [filter, setFilter] = useState<string>('')
  const [analysis, setAnalysis] = useState<Record<string, Loose>>({})
  const [busy, setBusy] = useState<string>()
  const [err, setErr] = useState<string>()
  const shown = items.filter((c) => !filter || str(c, 'tier') === filter)

  const [editing, setEditing] = useState<Loose | null>(null)
  const [deleting, setDeleting] = useState<Loose | null>(null)
  async function analyze(cid: string, web = false) {
    setBusy(cid + (web ? ':web' : ''))
    setErr(undefined)
    try {
      const r = web ? await api.analyzeCompetitorWeb(id, cid) : await api.analyzeCompetitor(id, cid)
      setAnalysis((a) => ({ ...a, [cid]: r }))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  return (
    <>
      <PageHeader
        label="Конкуренти"
        title="хто ще *поруч*"
        description="Профілі конкурентів з урахуванням рівня ринку. Дані з інтернету — контекст ринку, найнижчий рівень доказів."
        method={<p>Профіль будується з публічних джерел і порівнюється лише з конкурентами того самого рівня (mass, niche, premium, luxury). Факт приймається лише за двох незалежних джерел.</p>}
      />
      {canEdit && <AddCompetitor projectId={id} onAdded={comps.reload} />}
      <PositioningMap projectId={id} refreshKey={comps.data} />
      <InlineError message={err} />
      <Section
        title="Профілі"
        id="comp-h"
        actions={
          <div className="flex flex-wrap gap-1" role="group" aria-label="Фільтр за рівнем ринку">
            {[{ value: '', label: 'Усі' }, ...TIERS].map((t) => (
              <button
                key={t.value}
                type="button"
                aria-pressed={filter === t.value}
                onClick={() => setFilter(t.value)}
                className={cn('rounded-md border-2 px-4 py-1 font-bold cursor-pointer focus-visible:outline-2 focus-visible:outline-ring', filter === t.value ? 'border-foreground bg-foreground text-background' : 'border-border hover:bg-muted')}
              >
                {t.value ? TIER_LABEL[t.value] : t.label}
              </button>
            ))}
          </div>
        }
      >
        <DataState loading={comps.loading} error={comps.error} empty={shown.length === 0} onRetry={comps.reload} emptyTitle="Конкурентів ще немає" emptyHint="Додай конкурента вище.">
          <div className="grid gap-4 md:grid-cols-2">
            {shown.map((c, i) => {
              const cid = str(c, 'id') ?? String(i)
              const stored = pick<Loose>(c, 'profile', 'analysis')
              const a = analysis[cid] ?? (stored && typeof stored === 'object' && Object.keys(stored).length > 0 ? stored : undefined)
              const url = str(c, 'url')
              return (
                <Card key={cid}>
                  <CardHeader>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <CardTitle as="h3">{str(c, 'name')}</CardTitle>
                        <div className="mt-1 flex flex-wrap items-center gap-2">
                          {str(c, 'tier') && <Badge variant="accent">{str(c, 'tier_label') ?? TIER_LABEL[str(c, 'tier') ?? ''] ?? str(c, 'tier')}</Badge>}
                          {url && (
                            <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                              сайт <ExternalLink className="size-3" aria-hidden />
                              <span className="sr-only">(відкриється в новій вкладці)</span>
                            </a>
                          )}
                        </div>
                      </div>
                      {canEdit && (
                        <div className="flex shrink-0 gap-1">
                          <Button variant="ghost" size="icon" className="size-8" onClick={() => setEditing(c)} aria-label={`Редагувати ${str(c, 'name')}`} title="Редагувати">
                            <Pencil aria-hidden />
                          </Button>
                          <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-destructive" onClick={() => setDeleting(c)} aria-label={`Видалити ${str(c, 'name')}`} title="Видалити">
                            <Trash2 aria-hidden />
                          </Button>
                        </div>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="flex flex-col gap-3">
                    {str(c, 'notes') && <p className="text-sm text-muted-foreground">{str(c, 'notes')}</p>}
                    {canEdit && (
                      <div className="flex flex-wrap items-center gap-2">
                        <Button variant="outline" size="sm" onClick={() => analyze(cid)} disabled={!!busy}>
                          {busy === cid ? 'Аналізуємо…' : 'Аналіз за нотатками'}
                        </Button>
                        <Button variant="outline" size="sm" onClick={() => analyze(cid, true)} disabled={!!busy}>
                          {busy === `${cid}:web` ? 'Шукаємо…' : 'Аналіз з пошуком в інтернеті'}
                        </Button>
                        <BudgetNote />
                      </div>
                    )}
                    {a && (
                      <div className="rounded-md border border-border bg-muted/30 p-4">
                        <AutoView data={a} />
                      </div>
                    )}
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </DataState>
      </Section>
      {editing && <EditCompetitor projectId={id} c={editing} onClose={() => setEditing(null)} onSaved={comps.reload} />}
      {deleting && (
        <ConfirmDialog
          title={`Видалити «${str(deleting, 'name')}»?`}
          description="Профіль і результати аналізу буде видалено."
          confirmLabel="Видалити"
          destructive
          onConfirm={async () => {
            await api.deleteCompetitor(id, str(deleting, 'id') ?? '')
            comps.reload()
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}

function EditCompetitor({ projectId, c, onClose, onSaved }: { projectId: string; c: Loose; onClose: () => void; onSaved: () => void }) {
  const [name, setName] = useState(str(c, 'name') ?? '')
  const [tier, setTier] = useState(str(c, 'tier') ?? 'niche')
  const [url, setUrl] = useState(str(c, 'url') ?? '')
  const [notes, setNotes] = useState(str(c, 'notes') ?? '')
  return (
    <ConfirmDialog
      title="Редагувати конкурента"
      confirmLabel="Зберегти"
      onConfirm={async () => {
        await api.patchCompetitor(projectId, str(c, 'id') ?? '', { name: name.trim(), tier, url: url.trim() || null, notes: notes.trim() })
        onSaved()
      }}
      onClose={onClose}
    >
      <Field label="Назва" htmlFor="ec-n">
        <Input id="ec-n" value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label="Рівень ринку" htmlFor="ec-t">
        <Select id="ec-t" value={tier} onValueChange={setTier} options={TIERS} />
      </Field>
      <Field label="Сайт" htmlFor="ec-u">
        <Input id="ec-u" type="url" value={url} onChange={(e) => setUrl(e.target.value)} />
      </Field>
      <Field label="Нотатки" htmlFor="ec-no">
        <Textarea id="ec-no" value={notes} onChange={(e) => setNotes(e.target.value)} />
      </Field>
    </ConfirmDialog>
  )
}

/** Карта позиціонування: дві осі, конкуренти й наш бренд. Позиції — оцінка за профілями, не вимір. */
function PositioningMap({ projectId, refreshKey }: { projectId: string; refreshKey?: unknown }) {
  const m = useApi(() => api.competitorMap(projectId), [projectId, refreshKey])
  const points = list<Loose>(m.data, 'points')
  if (m.loading || m.error || points.length === 0) return null
  const axes = (pick<Loose>(m.data, 'axes') ?? {}) as Loose
  const ax = (k: string) => arr<unknown>(axes, k).map(textOf)
  const [xl, xr] = ax('x')
  const [yb, yt] = ax('y')
  const [lo, hi] = arr<number>(m.data, 'scale').length === 2 ? arr<number>(m.data, 'scale') : [1, 5]
  const missing = arr<string>(m.data, 'missing')
  const W = 560
  const H = 380
  const pad = 48
  const share = (v: number) => Math.max(0, Math.min(1, (v - lo) / (hi - lo)))
  const placed = placeLabels(
    points.map((p) => {
      const own = pick(p, 'own') === true
      const tier = str(p, 'tier')
      return {
        own,
        name: str(p, 'name') ?? '',
        label: `${str(p, 'name')}${tier && !own ? ` · ${TIER_LABEL[tier] ?? tier}` : ''}`,
        x: pad + share(num(p, 'x') ?? lo) * (W - 2 * pad),
        y: H - pad - share(num(p, 'y') ?? lo) * (H - 2 * pad),
      }
    }),
    W,
  )
  return (
    <Section title="Карта позиціонування" description={str(m.data, 'note') ?? 'Позиції оцінено за профілями конкурентів; це орієнтир для обговорення, а не вимір сприйняття покупців.'} id="comp-map-h">
      <Card>
        <CardContent className="overflow-x-auto p-4">
          <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto w-full max-w-2xl" role="img" aria-label={`Карта позиціонування: ${points.map((p) => `${str(p, 'name')} (${num(p, 'x')}; ${num(p, 'y')})`).join(', ')}`}>
            <line x1={pad} x2={W - pad} y1={H / 2} y2={H / 2} className="stroke-border" />
            <line y1={pad} y2={H - pad} x1={W / 2} x2={W / 2} className="stroke-border" />
            <text x={pad} y={H / 2 + 16} className="fill-muted-foreground text-[12px]">{xl}</text>
            <text x={W - pad} y={H / 2 + 16} textAnchor="end" className="fill-muted-foreground text-[12px]">{xr}</text>
            <text x={W / 2 + 6} y={H - pad + 16} className="fill-muted-foreground text-[12px]">{yb}</text>
            <text x={W / 2 + 6} y={pad - 10} className="fill-muted-foreground text-[12px]">{yt}</text>
            {placed.map((p) => (
              <g key={p.name}>
                <circle cx={p.cx} cy={p.y} r={p.own ? 8 : 6} className={p.own ? 'fill-primary' : 'fill-muted-foreground/60'} />
                <text x={p.tx} y={p.ty} textAnchor={p.anchor} className={p.own ? 'fill-primary text-[12px] font-semibold' : 'fill-foreground text-[12px]'}>
                  {p.label}
                </text>
              </g>
            ))}
          </svg>
          <p className="mt-2 text-center text-xs text-muted-foreground">
            Обидві осі — від {lo} до {hi}. Точки з однаковою оцінкою стоять поруч.
            {missing.length > 0 && ` Ще не проаналізовані й тому не на карті: ${missing.join(', ')}.`}
          </p>
        </CardContent>
      </Card>
    </Section>
  )
}

type MapPoint = { own: boolean; name: string; label: string; x: number; y: number }

/** Однакові оцінки — звичайна річ на шкалі від 1 до 5, тож точки розсуваються, а підписи не накладаються. */
function placeLabels(points: MapPoint[], width: number) {
  const same = new Map<string, number>()
  const taken: { from: number; to: number; y: number }[] = []
  return points.map((p) => {
    const key = `${Math.round(p.x / 12)}:${Math.round(p.y / 12)}`
    const order = same.get(key) ?? 0
    same.set(key, order + 1)
    const left = p.x > width / 2
    const cx = p.x + order * (left ? -14 : 14)
    const tx = left ? p.x + 8 : p.x - 8
    const w = p.label.length * 7
    const [from, to] = left ? [tx - w, tx] : [tx, tx + w]
    let ty = p.y - 14
    while (taken.some((t) => Math.abs(t.y - ty) < 14 && t.from < to && from < t.to)) ty -= 14
    taken.push({ from, to, y: ty })
    return { ...p, cx, tx, ty, anchor: left ? ('end' as const) : ('start' as const) }
  })
}

function AddCompetitor({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const [name, setName] = useState('')
  const [tier, setTier] = useState('niche')
  const [url, setUrl] = useState('')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      await api.addCompetitor(projectId, { name: name.trim(), tier, url: url.trim() || undefined, notes: notes.trim() || undefined })
      setName('')
      setUrl('')
      setNotes('')
      onAdded()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card className="mb-10">
      <CardHeader>
        <CardTitle as="h2">
          Додати конкурента
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
          <Field label="Назва" htmlFor="c-name">
            <Input id="c-name" value={name} onChange={(e) => setName(e.target.value)} required />
          </Field>
          <Field label="Рівень ринку" htmlFor="c-tier">
            <Select id="c-tier" value={tier} onValueChange={setTier} options={TIERS} />
          </Field>
          <Field label="Сайт" htmlFor="c-url">
            <Input id="c-url" type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />
          </Field>
          <Field label="Нотатки" htmlFor="c-notes">
            <Textarea id="c-notes" value={notes} onChange={(e) => setNotes(e.target.value)} className="min-h-[40px]" />
          </Field>
          <div className="md:col-span-2">
            <InlineError message={error} />
            <Button type="submit" disabled={pending || !name.trim()} className="mt-1">
              {pending ? 'Додаємо…' : 'Додати'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
