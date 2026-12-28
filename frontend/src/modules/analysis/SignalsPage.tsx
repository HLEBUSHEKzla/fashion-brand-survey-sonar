import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { PageHeader, Section } from '@/components/page'
import { DataState } from '@/components/states'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { EVIDENCE_HINTS, EVIDENCE_LABELS, EvidenceBadge, normalizeEvidence, type EvidenceLevel } from '@/components/evidence'
import { FragmentLink } from '@/components/quote'
import { Link } from 'react-router-dom'
import { num, pick, str, type Loose } from '@/lib/utils'
import { cn } from '@/lib/utils'
import { normalizeHypotheses, normalizeSignals, normalizeThemes, type Hypothesis } from './model'
import { QUADRANTS, QuoteList, SignalCard } from './SignalCard'

const LEVELS: EvidenceLevel[] = ['hypothesis', 'signal', 'confirmed', 'behavior']

export function SignalsPage() {
  const { id } = useProject()
  const sig = useApi(() => api.signals(id), [id])
  const signals = normalizeSignals(sig.data)
    .slice()
    .sort((a, b) => Number(b.level ?? 0) - Number(a.level ?? 0) || (b.respondents ?? 0) - (a.respondents ?? 0))
  const hypotheses = normalizeHypotheses(sig.data)
  const loc = useLocation()
  const [tab, setTab] = useState('signals')
  const [levels, setLevels] = useState<Set<EvidenceLevel>>(new Set())
  const [onlyFragile, setOnlyFragile] = useState(false)
  // Посилання на сигнал працює з будь-якої вкладки і з увімкненим фільтром: спершу показуємо картку, потім прокручуємо.
  useEffect(() => {
    if (!loc.hash.startsWith('#signal-') || !signals.length) return
    setTab('signals')
    setLevels(new Set())
    setOnlyFragile(false)
    const t = setTimeout(() => document.getElementById(decodeURIComponent(loc.hash.slice(1)))?.scrollIntoView({ block: 'start' }), 50)
    return () => clearTimeout(t)
    // loc.key: повторний клік по тому самому посиланню теж має спрацювати
  }, [loc.hash, loc.key, signals.length])
  const shown = signals.filter((s) => (levels.size === 0 || levels.has(normalizeEvidence(s.level))) && (!onlyFragile || s.fragile))
  const counts = Object.fromEntries(LEVELS.map((l) => [l, signals.filter((s) => normalizeEvidence(s.level) === l).length])) as Record<EvidenceLevel, number>

  function toggle(l: EvidenceLevel) {
    setLevels((prev) => {
      const n = new Set(prev)
      if (n.has(l)) n.delete(l)
      else n.add(l)
      return n
    })
  }

  return (
    <>
      <PageHeader
        label="Сигнали"
        title="що справді *повторюється*"
        description="Що помічено, у кого і скільки, докази за і проти, рівень доказовості, стійкість і вердикт скептика. Що з цим робити — вирішує команда."
        method={
          <>
            <p>Рівень доказовості виставляє код за правилами, а не модель: гіпотеза → сигнал → підтверджено (тріангуляція) → перевірено поведінкою.</p>
            <p>Підтримка рахується за кількістю різних респондентів, а не згадок. Аналіз «без одного» (LOO): якщо без будь-якого респондента склад топ-5 змінюється, сигнал позначається «крихким».</p>
            <p>Скептик працює на іншій моделі й перевіряє висновки за Chain-of-Verification: тримається, слабшає або не тримається.</p>
          </>
        }
      />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Розділи аналізу" className="flex-wrap">
          <TabsTrigger value="signals">Сигнали</TabsTrigger>
          <TabsTrigger value="matrix">Важливо × підходить бренду</TabsTrigger>
          <TabsTrigger value="themes">Теми</TabsTrigger>
          <TabsTrigger value="saturation">Стабілізація кодів</TabsTrigger>
        </TabsList>
        <TabsContent value="signals">
          <fieldset className="mb-6 flex flex-wrap items-center gap-2">
            <legend className="sr-only">Фільтр за рівнем доказовості</legend>
            <span className="mr-1 text-sm text-muted-foreground" aria-hidden>
              Рівень:
            </span>
            {LEVELS.map((l) => (
              <button
                key={l}
                type="button"
                aria-pressed={levels.has(l)}
                onClick={() => toggle(l)}
                title={EVIDENCE_HINTS[l]}
                className={cn(
                  'rounded-md border-2 px-4 py-1 font-bold focus-visible:outline-2 focus-visible:outline-ring cursor-pointer',
                  levels.has(l) ? 'border-foreground bg-foreground text-background' : 'border-border hover:bg-muted',
                )}
              >
                {EVIDENCE_LABELS[l]} <span className="tabular-nums text-muted-foreground">{counts[l]}</span>
              </button>
            ))}
            <button
              type="button"
              aria-pressed={onlyFragile}
              onClick={() => setOnlyFragile((v) => !v)}
              className={cn(
                'rounded-md border-2 px-4 py-1 font-bold focus-visible:outline-2 focus-visible:outline-ring cursor-pointer',
                onlyFragile ? 'border-foreground bg-foreground text-background' : 'border-border hover:bg-muted',
              )}
            >
              Лише крихкі
            </button>
            <span className="ml-auto text-sm text-muted-foreground" aria-live="polite">
              Показано {shown.length} з {signals.length}
            </span>
          </fieldset>
          <DataState loading={sig.loading} error={sig.error} empty={shown.length === 0} onRetry={sig.reload} emptyTitle={signals.length ? 'Немає сигналів за цим фільтром' : 'Ще немає сигналів'} emptyHint={signals.length ? 'Зміни фільтр.' : 'Сигнали з’являються після етапів «Теми» і «Сигнали» — запусти конвеєр.'}>
            <div className="flex flex-col gap-8">
              {shown.map((s) => (
                <div key={s.id} id={`signal-${s.id}`} className="scroll-mt-24">
                  <SignalCard s={s} onChanged={sig.reload} />
                </div>
              ))}
            </div>
          </DataState>
          {hypotheses.length > 0 && (
            <div className="mt-10">
              <HypothesesBlock items={hypotheses} />
            </div>
          )}
        </TabsContent>
        <TabsContent value="matrix">
          <QuadrantMatrix signals={signals} />
        </TabsContent>
        <TabsContent value="themes">
          <ThemesTab projectId={id} />
        </TabsContent>
        <TabsContent value="saturation">
          <SaturationTab projectId={id} />
        </TabsContent>
      </Tabs>
    </>
  )
}

function ThemesTab({ projectId }: { projectId: string }) {
  const t = useApi(() => api.themes(projectId), [projectId])
  const themes = normalizeThemes(t.data)
  return (
    <DataState loading={t.loading} error={t.error} empty={themes.length === 0} onRetry={t.reload} emptyHint="Теми з’являються після етапу «Теми» — запусти конвеєр.">
      <p className="mb-4 max-w-3xl text-sm text-muted-foreground">{str(t.data, 'note') ?? 'Claude групує коди в теми; незалежна тематична модель на TF-IDF їх перевіряє. Для кожної теми окремо шукаються суперечливі випадки.'}</p>
      <div className="grid gap-4 md:grid-cols-2">
        {themes.map((th) => (
          <Card key={th.id}>
            <CardContent className="flex flex-col gap-3 p-5">
              <div className="flex flex-wrap items-center gap-2">
                {th.level !== undefined && <EvidenceBadge level={th.level} />}
                {th.respondents !== undefined && <Badge variant="outline">{th.respondents} респонд.</Badge>}
                {th.modelSupport !== undefined && (
                  <Badge variant={th.modelSupport ? 'accent' : 'muted'} title={th.modelWords.length ? `Слова теми NMF: ${th.modelWords.join(', ')}` : undefined}>
                    NMF {th.modelSupport ? 'підтримує' : 'не підтримує'}
                    {th.modelOverlap !== undefined && ` · збіг ${Math.round(th.modelOverlap * 100)}%`}
                  </Badge>
                )}
              </div>
              <h3 className="font-serif text-xl italic">{th.name}</h3>
              {th.description && <p className="text-sm text-muted-foreground">{th.description}</p>}
              {th.codes.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {th.codes.map((c, i) => (
                    <Badge key={i} variant="accent">
                      {c}
                    </Badge>
                  ))}
                  {th.opposing.map((c) => (
                    <Badge key={`o-${c}`} variant="outline" title="Люди з цим кодом кажуть протилежне">
                      проти: {c}
                    </Badge>
                  ))}
                </div>
              )}
              <div>
                <p className="mb-1 label-caps text-muted-foreground">За — {th.evidence.length} цит.</p>
                {th.evidence.length ? <QuoteList quotes={th.evidence} tone="for" limit={3} /> : <p className="text-sm text-destructive">Дослівних цитат немає.</p>}
              </div>
              <div>
                <p className="mb-1 label-caps text-muted-foreground">Проти — {th.counter.length || th.counterIds.length} цит.</p>
                {th.counter.length ? (
                  <QuoteList quotes={th.counter} tone="against" limit={2} />
                ) : th.counterIds.length ? (
                  <div className="flex flex-wrap gap-2">
                    {th.counterIds.map((f) => (
                      <FragmentLink key={f} id={f} />
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">{th.counterNote ?? 'Протилежних випадків не знайдено.'}</p>
                )}
              </div>
              {th.modelWords.length > 0 && (
                <p className="text-xs text-muted-foreground">
                  Слова теми в NMF: {th.modelWords.join(', ')}
                  {th.modelThreshold !== undefined && ` · поріг збігу ${Math.round(th.modelThreshold * 100)}%`}
                </p>
              )}
              {th.unknowns && <p className="text-xs text-muted-foreground">Що невідомо: {th.unknowns}</p>}
            </CardContent>
          </Card>
        ))}
      </div>
    </DataState>
  )
}

function SaturationTab({ projectId }: { projectId: string }) {
  const s = useApi(() => api.saturation(projectId), [projectId])
  const d = s.data
  const per = (Array.isArray(pick(d, 'new_per_interview')) ? (pick(d, 'new_per_interview') as unknown[]) : []).map((x) => Number(x) || 0)
  const max = Math.max(1, ...per)
  const tail = num(d, 'tail_share')
  const outside = pick(d, 'outside_codebook')
  return (
    <DataState loading={s.loading} error={s.error} empty={per.length === 0} onRetry={s.reload} emptyHint="Рахується після кодування інтерв’ю.">
      <Section
        title="Стабілізація кодів"
        description="Скільки нових кодів у середньому дає кожна наступна розмова. Порядок розмов перемішується випадково багато разів, щоб результат не залежав від того, хто був першим."
        id="sat-h"
      >
        {str(d, 'summary') && <p className="mb-4 text-sm">{str(d, 'summary')}</p>}
        <ol className="flex flex-col gap-4" aria-label="Середня кількість нових кодів за порядковим номером розмови">
          {per.map((n, i) => (
            <li key={i} className="grid grid-cols-[7rem_1fr_3rem] items-center gap-3 text-sm">
              <span className="text-xs text-muted-foreground">розмова {i + 1}</span>
              <span className="h-6 rounded-sm bg-primary" style={{ width: `${(n / max) * 100}%`, minWidth: n ? 4 : 0 }} aria-hidden />
              <span className="tabular-nums">{n.toFixed(1)}</span>
            </li>
          ))}
        </ol>
        <div className="mt-4 grid gap-2 text-sm md:grid-cols-2">
          {tail !== undefined && (
            <p>
              <span className="font-medium">Частка нових кодів в останній третині розмов: </span>
              {Math.round(tail * 100)}%
            </p>
          )}
          {outside !== undefined && (
            <p>
              <span className="font-medium">Фрагментів поза кодбуком: </span>
              {typeof outside === 'number' ? outside : Array.isArray(outside) ? outside.length : String(outside)}
            </p>
          )}
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          {str(d, 'caveat') ?? 'Затухання нових кодів не доводить, що тему вичерпано: інша група людей може дати нові коди (Guest, Namey, Chen, 2020).'}
        </p>
      </Section>
    </DataState>
  )
}

function QuadrantMatrix({ signals }: { signals: ReturnType<typeof normalizeSignals> }) {
  const order = ['core', 'give_up', 'niche', 'drop'] as const
  const unknown = signals.filter((x) => !x.quadrant || x.quadrant === 'unknown')
  if (!signals.some((x) => x.quadrant && x.quadrant !== 'unknown'))
    return <p className="text-sm text-muted-foreground">Матриця ще не побудована: потрібні ДНК бренду (екран «План і аудит») і перерахунок сигналів.</p>
  return (
    <Section
      title="Важливо респондентам × підходить бренду"
      description="Вертикаль — наскільки часто тема болить людям у цій вибірці; горизонталь — чи збігається з ДНК бренду. Це спосіб розкласти сигнали, а не вирішення, що робити."
      id="quadrant-h"
    >
      <div className="grid gap-8 md:grid-cols-2" role="list">
        {order.map((q) => {
          const items = signals.filter((x) => x.quadrant === q)
          return (
            <div key={q} role="listitem" className="border-t-2 border-foreground pt-6">
              <h3 className="font-serif text-xl italic">{QUADRANTS[q].label}</h3>
              <p className="mb-2 text-xs text-muted-foreground">{QUADRANTS[q].hint}</p>
              {items.length ? (
                <ul className="flex flex-col gap-1 text-sm">
                  {items.map((x) => (
                    <li key={x.id}>
                      <Link to={`#signal-${x.id}`} className="text-primary hover:underline">
                        <span className="font-mono text-xs">{x.id}</span> {x.title}
                      </Link>
                      {x.share?.value !== undefined && <span className="text-xs text-muted-foreground"> · {Math.round(x.share.value * 100)}% вибірки</span>}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">—</p>
              )}
            </div>
          )
        })}
      </div>
      {unknown.length > 0 && <p className="mt-3 text-sm text-muted-foreground">Без місця на матриці (недостатньо даних): {unknown.map((x) => x.id).join(', ')}</p>}
    </Section>
  )
}

const HYP_STATUS: Record<string, { label: string; cls: string }> = {
  supported: { label: 'дані підтримують', cls: 'bg-[var(--ev-behavior-bg)] text-[var(--ev-behavior-fg)]' },
  contradicted: { label: 'дані суперечать', cls: 'border-destructive bg-transparent text-destructive' },
  not_enough: { label: 'даних недостатньо', cls: 'bg-muted text-muted-foreground' },
}

function CriteriaChecks({ checks, rest }: { checks: Loose[]; rest?: string }) {
  return (
    <div className="mt-2 rounded-lg bg-muted/40 p-3 text-xs">
      <p className="mb-1 label-caps text-muted-foreground">Критерій у цифрах</p>
      <ul className="flex flex-col gap-1">
        {checks.map((c, i) => (
          <li key={i}>
            <span className="text-muted-foreground">{c.side === 'support' ? 'підтвердження: ' : 'спростування: '}</span>
            {str(c, 'text')} —{' '}
            <strong>{c.result === true ? 'виконано' : c.result === false ? 'не виконано' : 'замало даних'}</strong>
            {c.shaky === true && <span className="text-muted-foreground"> · поріг у межах похибки, на більшій вибірці може змінитися</span>}
          </li>
        ))}
      </ul>
      {rest && <p className="mt-1 text-muted-foreground">Цифрами не перевірити: {rest}</p>}
    </div>
  )
}

function HypothesesBlock({ items }: { items: Hypothesis[] }) {
  return (
    <Section
      title="Гіпотези команди проти даних"
      description="Гіпотези з плану, зіставлені з даними вже після розбору «наосліп». Де команда записала числовий критерій, модель перекладає його у формулу, не бачачи відповідей, а вердикт рахує код. Збіг не означає доведення: дивись на рівень доказовості пов’язаних сигналів."
      id="hyp-h"
    >
      <ul className="flex flex-col divide-y divide-border border-y border-border">
        {items.map((h) => {
          const st = HYP_STATUS[h.status] ?? { label: h.status || 'не перевірено', cls: 'bg-muted text-muted-foreground' }
          return (
            <li key={h.id} className="flex flex-col gap-1.5 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-muted-foreground">{h.id}</span>
                <Badge className={`border-transparent ${st.cls}`}>{st.label}</Badge>
                {h.signalKeys.map((k) => (
                  <Link key={k} to={`#signal-${k}`} className="font-mono text-xs text-primary hover:underline">
                    {k}
                  </Link>
                ))}
              </div>
              <p className="text-sm">{h.text}</p>
              {h.explanation && <p className="text-xs text-muted-foreground">{h.explanation}</p>}
              {h.checks.length > 0 && <CriteriaChecks checks={h.checks} rest={h.notCountable} />}
              {(h.quotesFor.length > 0 || h.quotesAgainst.length > 0) ? (
                <div className="mt-2 grid gap-4 md:grid-cols-2">
                  <div>
                    <p className="mb-1 label-caps text-muted-foreground">За — {h.quotesFor.length}</p>
                    {h.quotesFor.length ? <QuoteList quotes={h.quotesFor} tone="for" limit={2} /> : <p className="text-sm text-muted-foreground">Немає.</p>}
                  </div>
                  <div>
                    <p className="mb-1 label-caps text-muted-foreground">Проти — {h.quotesAgainst.length}</p>
                    {h.quotesAgainst.length ? <QuoteList quotes={h.quotesAgainst} tone="against" limit={2} /> : <p className="text-sm text-muted-foreground">Не знайдено.</p>}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">Цитат до цієї гіпотези немає — висновок спирається лише на пов’язані сигнали.</p>
              )}
            </li>
          )
        })}
      </ul>
    </Section>
  )
}
