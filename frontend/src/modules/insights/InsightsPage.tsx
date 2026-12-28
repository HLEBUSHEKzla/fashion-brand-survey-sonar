import { useMemo, useState } from 'react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, EmptyState } from '@/components/states'
import { FragmentLink, Quote } from '@/components/quote'
import { QuoteList } from '../analysis/SignalCard'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'

const LEVEL: Record<string, { label: string; cls: string }> = {
  A: { label: 'атрибут', cls: 'bg-muted text-foreground' },
  C: { label: 'наслідок', cls: 'bg-accent-soft text-primary' },
  V: { label: 'цінність', cls: 'bg-[var(--ev-confirmed-bg)] text-[var(--ev-confirmed-fg)]' },
}

export function InsightsPage() {
  const { id } = useProject()
  const q = useApi(() => api.insights(id), [id])
  const d = q.data ?? {}
  const empty =
    !q.loading &&
    !list(d, 'segments').length &&
    !list(d, 'ladders').length &&
    !list(d, 'say_do_gaps').length &&
    !list(d, 'lead_users').length &&
    !list(d, 'aesthetics').length &&
    !list(pick(d, 'matrix'), 'rows').length
  return (
    <>
      <PageHeader
        title="Глибинний шар"
        description="Що стоїть за відповідями: сегменти, ланцюжки «атрибут → наслідок → цінність», розрив між словами й діями, лідери-користувачі, естетичні полюси."
        method={
          <>
            <p>
              Драбини — laddering і карта ієрархії цінностей (Reynolds &amp; Gutman, 1988): кожен ланцюжок зібрано з одного фрагмента відповіді. Карта показує лише зв’язки, які трапились
              не рідше за обраний поріг.
            </p>
            <p>Розрив слів і дій шукається лише там, де та сама людина і заявляє, і описує поведінку; це підказка для перевірки, а не доказ.</p>
            <p>Сегменти — якісні групи за схожістю потреб, не статистичні кластери; частки всередині вибірки не переносяться на ринок.</p>
          </>
        }
      />
      {pick(d, 'insufficient_evidence') ? (
        <p role="status" className="mb-6 rounded-md border border-border bg-muted/50 px-4 py-2 text-sm">
          Даних для частини висновків недостатньо: {typeof pick(d, 'insufficient_evidence') === 'string' ? str(d, 'insufficient_evidence') : 'деякі блоки порожні або спираються на одиничні відповіді.'}
        </p>
      ) : null}
      <DataState loading={q.loading} error={q.error} empty={empty} onRetry={q.reload} emptyTitle="Глибинний шар ще не побудовано" emptyHint="Він з’являється після етапу «Глибинний шар» конвеєра (після тем).">
        <Tabs defaultValue="segments">
          <TabsList className="mb-6 flex-wrap">
            <TabsTrigger value="segments">Сегменти</TabsTrigger>
            <TabsTrigger value="ladders">Драбини й цінності</TabsTrigger>
            <TabsTrigger value="gaps">Слова й дії</TabsTrigger>
            <TabsTrigger value="lead">Лідери-користувачі</TabsTrigger>
            <TabsTrigger value="aesthetics">Естетика</TabsTrigger>
            <TabsTrigger value="matrix">Респондент × тема</TabsTrigger>
          </TabsList>
          <TabsContent value="segments"><Segments items={list<Loose>(d, 'segments')} /></TabsContent>
          <TabsContent value="ladders"><Ladders ladders={list<Loose>(d, 'ladders')} maps={pick<Loose>(d, 'value_maps') ?? {}} /></TabsContent>
          <TabsContent value="gaps"><Gaps items={list<Loose>(d, 'say_do_gaps')} /></TabsContent>
          <TabsContent value="lead"><LeadUsers items={list<Loose>(d, 'lead_users')} /></TabsContent>
          <TabsContent value="aesthetics"><Aesthetics items={list<Loose>(d, 'aesthetics')} /></TabsContent>
          <TabsContent value="matrix"><Matrix m={pick<Loose>(d, 'matrix') ?? {}} /></TabsContent>
        </Tabs>
      </DataState>
    </>
  )
}

function Chips({ title, items }: { title: string; items: unknown[] }) {
  if (!items.length) return null
  return (
    <div>
      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</h3>
      <ul className="list-disc space-y-0.5 pl-5 text-sm">
        {items.map((x, i) => (
          <li key={i}>{textOf(x)}</li>
        ))}
      </ul>
    </div>
  )
}

function Segments({ items }: { items: Loose[] }) {
  if (!items.length) return <EmptyState title="Сегментів немає" hint="Для сегментації замало відповідей або етап ще не виконано." />
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {items.map((s, i) => {
        const resp = arr<unknown>(s, 'respondents')
        return (
          <Card key={str(s, 'key') ?? i}>
            <CardContent className="flex flex-col gap-3 p-5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="muted" className="font-mono">{str(s, 'key')}</Badge>
                <Badge variant="outline">{resp.length || num(s, 'respondents') || 0} респонд. у вибірці</Badge>
              </div>
              <h2 className="font-serif text-lg font-semibold">{str(s, 'name')}</h2>
              {str(s, 'description') && <p className="text-sm text-muted-foreground">{str(s, 'description')}</p>}
              <div className="grid gap-3 sm:grid-cols-2">
                <Chips title="Потреби" items={arr(s, 'needs')} />
                <Chips title="Болі" items={arr(s, 'pains')} />
                <Chips title="Що тішить" items={arr(s, 'delights')} />
                <Chips title="Мова сегмента" items={arr(s, 'language')} />
              </div>
              {str(s, 'price_note') && <p className="text-sm"><span className="font-medium">Ціна: </span>{str(s, 'price_note')}</p>}
              {resp.length > 0 && <p className="text-xs text-muted-foreground">Респонденти: {resp.map(textOf).join(', ')}</p>}
              <div>
                <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">На чому стоїть — {list(s, 'evidence').length} цит.</h3>
                {list(s, 'evidence').length ? <QuoteList quotes={list(s, 'evidence')} tone="neutral" limit={2} /> : <p className="text-sm text-destructive">Цитат немає — опис сегмента не перевірити.</p>}
              </div>
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}

function Ladders({ ladders, maps }: { ladders: Loose[]; maps: Loose }) {
  const thresholds = Object.keys(maps).sort((a, b) => Number(a) - Number(b))
  const [th, setTh] = useState(thresholds[Math.min(1, thresholds.length - 1)] ?? '1')
  const edges = list<Loose>(maps[th])
  return (
    <div className="flex flex-col gap-8">
      <Section
        title="Карта ієрархії цінностей"
        description="Зв’язок «від → до», «прямих» — скільки разів елементи стоять поруч, «усього» — разом з опосередкованими. Вищий поріг лишає тільки стійкі ланцюжки."
        actions={
          thresholds.length > 0 && (
            <div role="radiogroup" aria-label="Поріг відсікання" className="flex items-center gap-1 text-sm">
              <span className="mr-1 text-muted-foreground">Поріг:</span>
              {thresholds.map((t) => (
                <button
                  key={t}
                  type="button"
                  role="radio"
                  aria-checked={t === th}
                  onClick={() => setTh(t)}
                  className={`rounded-md border px-2.5 py-1 tabular-nums focus-visible:outline-2 focus-visible:outline-ring ${t === th ? 'border-primary bg-accent-soft text-primary' : 'border-border hover:bg-muted'}`}
                >
                  {t}
                </button>
              ))}
            </div>
          )
        }
      >
        {edges.length ? (
          <ValueMap edges={edges} ladders={ladders} />
        ) : (
          <EmptyState title="Зв’язків на цьому порозі немає" hint="Зменште поріг або зберіть більше інтерв’ю." />
        )}
      </Section>
      <Section title="Драбини респондентів" description="Кожна драбина — з одного фрагмента: від властивості продукту до особистої цінності.">
        {ladders.length ? (
          <ul className="flex flex-col gap-3">
            {ladders.map((l, i) => (
              <li key={i} className="rounded-lg border border-border p-3">
                <div className="mb-2 flex items-center gap-2 text-xs text-muted-foreground">
                  <span>респондент {str(l, 'respondent')}</span>
                  {str(l, 'fragment') && <FragmentLink id={str(l, 'fragment') ?? ''} />}
                </div>
                <ol className="flex flex-wrap items-center gap-1.5 text-sm" aria-label="Від атрибута до цінності">
                  {list<Loose>(l, 'elements').map((e, j, a) => {
                    const lv = LEVEL[str(e, 'level') ?? ''] ?? LEVEL.A
                    return (
                      <li key={j} className="flex items-center gap-1.5">
                        <span className={`rounded-md px-2 py-0.5 ${lv.cls}`}>
                          <span className="sr-only">{lv.label}: </span>
                          {str(e, 'text')}
                        </span>
                        {j < a.length - 1 && <span aria-hidden className="text-muted-foreground">→</span>}
                      </li>
                    )
                  })}
                </ol>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title="Драбин немає" hint="Драбини будуються з інтерв’ю, де людина пояснює «чому це важливо»." />
        )}
      </Section>
    </div>
  )
}

/** Карта: три колонки (атрибути, наслідки, цінності) і лінії зв’язків, товщина = «усього». */
function ValueMap({ edges, ladders }: { edges: Loose[]; ladders: Loose[] }) {
  const levelOf = useMemo(() => {
    const m = new Map<string, string>()
    for (const l of ladders) for (const e of list<Loose>(l, 'elements')) if (str(e, 'text')) m.set(str(e, 'text')!, str(e, 'level') ?? 'A')
    return m
  }, [ladders])
  const nodes = Array.from(new Set(edges.flatMap((e) => [str(e, 'source') ?? '', str(e, 'target') ?? '']))).filter(Boolean)
  const cols: Record<string, string[]> = { A: [], C: [], V: [] }
  for (const n of nodes) (cols[levelOf.get(n) ?? 'C'] ?? cols.C).push(n)
  const rowH = 34
  const h = Math.max(...Object.values(cols).map((c) => c.length), 1) * rowH + 30
  const W = 900
  const colX: Record<string, number> = { A: 10, C: 330, V: 650 }
  const pos = new Map<string, { x: number; y: number }>()
  for (const [k, c] of Object.entries(cols)) c.forEach((n, i) => pos.set(n, { x: colX[k], y: 30 + i * rowH }))
  const maxT = Math.max(...edges.map((e) => num(e, 'total') ?? 1), 1)
  return (
    <div className="overflow-x-auto rounded-lg border border-border p-3">
      <svg viewBox={`0 0 ${W} ${h}`} className="min-w-[700px]" role="img" aria-label={`Карта цінностей: ${edges.length} зв’язків`}>
        {(['A', 'C', 'V'] as const).map((k) => (
          <text key={k} x={colX[k]} y={14} className="fill-muted-foreground text-[11px] font-semibold uppercase">
            {LEVEL[k].label}и
          </text>
        ))}
        {edges.map((e, i) => {
          const a = pos.get(str(e, 'source') ?? '')
          const b = pos.get(str(e, 'target') ?? '')
          if (!a || !b) return null
          const t = num(e, 'total') ?? 1
          return (
            <path
              key={i}
              d={`M${a.x + 240},${a.y} C${a.x + 290},${a.y} ${b.x - 50},${b.y} ${b.x},${b.y}`}
              fill="none"
              stroke="var(--primary)"
              strokeOpacity={0.25 + 0.6 * (t / maxT)}
              strokeWidth={1 + 4 * (t / maxT)}
            >
              <title>{`${str(e, 'source')} → ${str(e, 'target')}: прямих ${num(e, 'direct') ?? 0}, усього ${t}`}</title>
            </path>
          )
        })}
        {[...pos.entries()].map(([n, p]) => (
          <g key={n}>
            <rect x={p.x} y={p.y - 12} width={240} height={24} rx={6} className="fill-card stroke-border" />
            <text x={p.x + 8} y={p.y + 4} className="fill-foreground text-[12px]">
              {n.length > 34 ? `${n.slice(0, 33)}…` : n}
              <title>{n}</title>
            </text>
          </g>
        ))}
      </svg>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-muted-foreground">Зв’язки таблицею</summary>
        <Table caption="Зв’язки карти цінностей">
          <THead><TR><TH>Від</TH><TH>До</TH><TH className="text-right">Прямих</TH><TH className="text-right">Усього</TH></TR></THead>
          <TBody>
            {edges.map((e, i) => (
              <TR key={i}><TD>{str(e, 'source')}</TD><TD>{str(e, 'target')}</TD><TD className="text-right tabular-nums">{num(e, 'direct')}</TD><TD className="text-right tabular-nums">{num(e, 'total')}</TD></TR>
            ))}
          </TBody>
        </Table>
      </details>
    </div>
  )
}

function Gaps({ items }: { items: Loose[] }) {
  if (!items.length) return <EmptyState title="Розривів не знайдено" hint="Це не означає, що їх немає: розрив видно лише там, де людина і заявляє, і описує поведінку." />
  return (
    <div className="flex flex-col gap-4">
      {items.map((g, i) => (
        <Card key={i}>
          <CardContent className="grid gap-4 p-5 md:grid-cols-2">
            <div>
              <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Каже</h3>
              <Quote q={{ quote: str(g, 'says'), fragment: str(g, 'says_fragment'), respondent: str(g, 'respondent') }} tone="neutral" />
            </div>
            <div>
              <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Робить</h3>
              <Quote q={{ quote: str(g, 'does'), fragment: str(g, 'does_fragment'), respondent: str(g, 'respondent') }} tone="against" />
            </div>
            {str(g, 'note') && <p className="text-sm text-muted-foreground md:col-span-2">{str(g, 'note')}</p>}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

function LeadUsers({ items }: { items: Loose[] }) {
  if (!items.length) return <EmptyState title="Лідерів-користувачів не знайдено" hint="Лідер-користувач (von Hippel) — людина, яка вже сама доробляє продукт під себе." />
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {items.map((l, i) => (
        <Card key={i}>
          <CardContent className="flex flex-col gap-3 p-5">
            <Quote q={{ quote: str(l, 'quote'), fragment: str(l, 'fragment'), respondent: str(l, 'respondent') }} tone="neutral" />
            {str(l, 'behaviour') && <p className="text-sm"><span className="font-medium">Що робить сама: </span>{str(l, 'behaviour')}</p>}
            {str(l, 'idea') && <p className="text-sm"><span className="font-medium">Ідея для перевірки: </span>{str(l, 'idea')}</p>}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

function Aesthetics({ items }: { items: Loose[] }) {
  if (!items.length) return <EmptyState title="Профілю естетики немає" />
  return (
    <div className="flex flex-col gap-5">
      <p className="text-sm text-muted-foreground">Позиція від −3 до +3 між полюсами — усереднена оцінка висловлювань вибірки, не вимір на шкалі.</p>
      {items.map((a, i) => {
        const p = Math.max(-3, Math.min(3, num(a, 'position') ?? 0))
        return (
          <div key={i} className="rounded-lg border border-border p-4">
            <div className="flex items-center justify-between text-sm font-medium">
              <span>{str(a, 'left')}</span>
              <span>{str(a, 'right')}</span>
            </div>
            <div className="relative my-3 h-2 rounded-full bg-muted" role="img" aria-label={`${str(a, 'left')} — ${str(a, 'right')}: позиція ${p.toFixed(1)} з шкали від −3 до 3`}>
              <span className="absolute left-1/2 top-[-4px] h-4 w-px bg-border" aria-hidden />
              <span className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background bg-primary" style={{ left: `${((p + 3) / 6) * 100}%` }} aria-hidden />
            </div>
            <p className="text-xs text-muted-foreground">
              позиція {p > 0 ? '+' : ''}{p.toFixed(1)} · {arr(a, 'respondents').length || num(a, 'respondents') || 0} респонд.
            </p>
            {list<Loose>(a, 'quotes').length > 0 && (
              <div className="mt-3 flex flex-col gap-2">
                {list<Loose>(a, 'quotes').slice(0, 3).map((q, j) => (
                  <Quote key={j} q={q} tone="neutral" />
                ))}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

function Matrix({ m }: { m: Loose }) {
  const themes = list<Loose>(m, 'themes')
  const rows = list<Loose>(m, 'rows')
  if (!themes.length || !rows.length) return <EmptyState title="Матриці немає" hint="Вона будується після етапу «Теми»." />
  const max = Math.max(1, ...rows.flatMap((r) => Object.values(pick<Loose>(r, 'cells') ?? {}).map((v) => Number(v) || 0)))
  return (
    <div className="overflow-x-auto">
      <p className="mb-3 text-sm text-muted-foreground">Число — скільки фрагментів респондента віднесено до теми. Порожня клітинка не означає «проти», лише «не говорив».</p>
      <Table caption="Матриця респондент × тема">
        <THead>
          <TR>
            <TH>Респондент</TH>
            <TH>Сегмент</TH>
            {themes.map((t) => (
              <TH key={str(t, 'key')} className="text-center" title={str(t, 'name')}>
                {str(t, 'key')}
                <span className="sr-only"> {str(t, 'name')}</span>
              </TH>
            ))}
          </TR>
        </THead>
        <TBody>
          {rows.map((r) => {
            const cells = pick<Loose>(r, 'cells') ?? {}
            return (
              <TR key={str(r, 'respondent')}>
                <TD className="font-mono text-xs">{str(r, 'respondent')}</TD>
                <TD className="text-xs text-muted-foreground">{str(r, 'segment') ?? '—'}</TD>
                {themes.map((t) => {
                  const v = Number(cells[str(t, 'key') ?? '']) || 0
                  return (
                    <TD key={str(t, 'key')} className="p-1 text-center tabular-nums">
                      <span className="block rounded px-1 py-0.5 text-xs" style={v ? { background: `color-mix(in oklch, var(--primary) ${Math.round(15 + 60 * (v / max))}%, transparent)` } : undefined}>
                        {v || ''}
                      </span>
                    </TD>
                  )
                })}
              </TR>
            )
          })}
        </TBody>
      </Table>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {themes.map((t) => (
          <li key={str(t, 'key')}>
            <span className="font-mono">{str(t, 'key')}</span> — {str(t, 'name')}
          </li>
        ))}
      </ul>
    </div>
  )
}
