import { BusinessCard } from './BusinessCard'
import { QuoteList } from '../analysis/SignalCard'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { Link } from 'react-router-dom'
import { arr, formatDate, list, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState } from '@/components/states'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { EvidenceBadge, VerdictBadge } from '@/components/evidence'
import { DecisionForm } from '../pipeline/DecisionForm'
import { choiceLabel, gateKind, normalizePipeline } from '../pipeline/model'

function strings(v: unknown): string[] {
  if (v === undefined || v === null) return []
  if (Array.isArray(v)) return v.map(textOf).filter(Boolean)
  const s = textOf(v)
  return s ? [s] : []
}

function Block({ title, items, tone }: { title: string; items: string[]; tone?: 'muted' | 'danger' }) {
  if (!items.length) return null
  return (
    <div>
      <h4 className={`mb-1 text-xs font-semibold uppercase tracking-wide ${tone === 'danger' ? 'text-destructive' : 'text-muted-foreground'}`}>{title}</h4>
      <ul className="list-disc space-y-0.5 pl-5 text-sm">
        {items.map((x, i) => (
          <li key={i}>{x}</li>
        ))}
      </ul>
    </div>
  )
}

export function AlternativesPage() {
  const { id, canEdit } = useProject()
  const alts = useApi(() => api.alternatives(id), [id])
  const pipe = useApi(() => api.pipeline(id), [id])
  const decisions = useApi(() => api.decisions(id), [id])
  const items = list<Loose>(alts.data, 'alternatives')
  const gate = normalizePipeline(pipe.data).gate
  const waiting = gate && gateKind(gate.gate) === 'alternative' ? gate : undefined
  const lastChoice = list<Loose>(decisions.data, 'decisions').find((d) => str(d, 'gate') === 'alternative')
  const keyOf = (a: Loose, i: number) => str(a, 'key') ?? String.fromCharCode(65 + i)
  const titleOf = (k: string) => {
    const a = items.find((x, i) => keyOf(x, i) === k)
    return a ? `${k}: ${str(a, 'title', 'name') ?? ''}` : `Альтернатива ${k}`
  }
  const choiceValues = waiting?.options.length ? waiting.options.map((o) => o.value) : [...items.map(keyOf), 'all']
  const options = choiceValues.map((v) => ({ value: v, label: v === 'all' ? 'Усі три — перевірити в другій хвилі' : /^[A-Z]$/.test(v) ? titleOf(v) : choiceLabel(v, 'alternative') }))
  const chosen = lastChoice ? str(lastChoice, 'choice') : undefined

  return (
    <>
      <PageHeader
        title="Альтернативи"
        description="Три різні стратегії позиціонування — не одна «правильна» відповідь. Кожна каже, що закриває і від чого свідомо відмовляється."
        method={
          <>
            <p>Альтернативи синтезуються з прийнятих сигналів. Скептик (інша модель) до кожної додає найсильніший контраргумент і дані, які могли б її спростувати.</p>
            <p>Щоб уникнути позиційного упередження, альтернативи порівнюються у прямому й зворотному порядку; картки мають однаковий обмежений обсяг.</p>
          </>
        }
      />
      <DataState loading={alts.loading} error={alts.error} empty={items.length === 0} onRetry={alts.reload} emptyHint="Альтернативи з’являються після прийняття сигналів — запустіть конвеєр.">
        <div className="mb-12 grid gap-4 lg:grid-cols-3">
          {items.map((a, i) => {
            const k = keyOf(a, i)
            const skeptic = pick<Loose | string>(a, 'skeptic', 'skeptic_review', 'critique')
            const counter = [
              ...strings(pick(a, 'counter_arguments', 'counterarguments', 'skeptic_counterarguments')),
              ...(typeof skeptic === 'object' && skeptic ? strings(pick(skeptic, 'counterarguments', 'counter_arguments', 'summary')) : typeof skeptic === 'string' ? [skeptic] : []),
            ]
            const evidence = arr(a, 'evidence', 'quotes', 'supporting')
            const support = arr<Loose>(a, 'support')
            const signalKeys = arr<unknown>(a, 'signal_keys').map(textOf)
            const hyps = arr<unknown>(a, 'hypotheses_used').map(textOf)
            const isChosen = chosen === k || chosen === 'all'
            return (
              <Card key={k} className={`flex flex-col ${isChosen ? 'border-primary/60' : ''}`}>
                <CardHeader className="gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">Варіант {k}</Badge>
                    {isChosen && <Badge variant="accent">обрано для перевірки</Badge>}
                    {pick(a, 'evidence_level', 'level') !== undefined && <EvidenceBadge level={pick(a, 'evidence_level', 'level')} />}
                    {typeof skeptic === 'object' && skeptic && pick(skeptic, 'verdict') !== undefined && <VerdictBadge verdict={pick(skeptic, 'verdict')} />}
                  </div>
                  <h2 className="font-serif text-xl font-semibold leading-snug">{str(a, 'title', 'name', 'label') ?? `Альтернатива ${k}`}</h2>
                  {str(a, 'summary', 'description', 'positioning') && <p className="text-sm text-muted-foreground">{str(a, 'summary', 'description', 'positioning')}</p>}
                </CardHeader>
                <CardContent className="flex flex-1 flex-col gap-4">
                  <Block title="Сегмент" items={strings(pick(a, 'segment', 'segments', 'target', 'audience'))} />
                  <Block title="Які потреби закриває" items={strings(pick(a, 'needs', 'covers', 'needs_covered'))} />
                  <Block title="Естетика (Kansei)" items={strings(pick(a, 'aesthetic', 'aesthetics', 'kansei', 'visual_language'))} />
                  <Block title="Цінова гіпотеза" items={strings(pick(a, 'price', 'price_hypothesis', 'pricing'))} />
                  <Block title="Від чого відмовляється" items={strings(pick(a, 'gives_up', 'trade_offs', 'rejects', 'not_doing'))} />
                  <Block title="Ризики" items={strings(pick(a, 'risks'))} />
                  <Block title="Контраргументи скептика" items={counter} tone="danger" />
                  <Block title="Що перевірити в другій хвилі" items={strings(pick(a, 'to_validate', 'refuting_data', 'would_refute'))} />
                  {(signalKeys.length > 0 || hyps.length > 0) && (
                    <div className="text-sm">
                      <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">На чому тримається</h4>
                      {signalKeys.length > 0 ? (
                        <p>
                          Сигнали:{' '}
                          {signalKeys.map((sk, j) => (
                            <span key={sk}>
                              <Link to={`/projects/${id}/signals#signal-${sk}`} className="font-mono text-primary hover:underline">
                                {sk}
                              </Link>
                              {j < signalKeys.length - 1 ? ', ' : ''}
                            </span>
                          ))}
                        </p>
                      ) : (
                        <p className="text-destructive">Жодного сигналу з першої хвилі — лише гіпотези команди.</p>
                      )}
                      {hyps.length > 0 && <p className="text-muted-foreground">Гіпотези команди: {hyps.join(', ')}</p>}
                    </div>
                  )}
                  {support.length > 0 ? (
                    <div className="flex flex-col gap-3">
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Потреби й докази під ними</h4>
                      {support.map((sp, j) => {
                        const fr = arr(sp, 'for')
                        const ag = arr(sp, 'against')
                        const noSignal = !str(sp, 'key') || !str(sp, 'level_label')
                        return (
                          <div key={j} className="rounded-md border border-border p-3">
                            <p className="mb-1 flex flex-wrap items-center gap-2 text-sm font-medium">
                              {str(sp, 'key') && (
                                <Link to={`/projects/${id}/signals#signal-${str(sp, 'key')}`} className="font-mono text-xs text-primary hover:underline">
                                  {str(sp, 'key')}
                                </Link>
                              )}
                              {str(sp, 'title')}
                              {noSignal ? <Badge variant="outline" className="text-[var(--ev-signal-fg)]">припущення — сигналу немає</Badge> : <Badge variant="muted">{str(sp, 'level_label')}</Badge>}
                            </p>
                            {fr.length > 0 && <QuoteList quotes={fr} tone="for" limit={1} />}
                            {ag.length > 0 ? (
                              <div className="mt-2">
                                <QuoteList quotes={ag} tone="against" limit={1} />
                              </div>
                            ) : (
                              fr.length > 0 && <p className="mt-1 text-xs text-muted-foreground">Протилежних цитат не знайдено.</p>
                            )}
                            {fr.length === 0 && <p className="text-xs text-muted-foreground">Цитат немає.</p>}
                          </div>
                        )
                      })}
                    </div>
                  ) : (
                    evidence.length > 0 && (
                      <div className="flex flex-col gap-2">
                        <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Докази</h4>
                        <QuoteList quotes={evidence} tone="for" limit={3} />
                      </div>
                    )
                  )}
                  <BusinessCard projectId={id} altKey={k} card={pick<Loose>(a, 'business_card')} canEdit={canEdit} onSaved={alts.reload} />
                </CardContent>
              </Card>
            )
          })}
        </div>
        <Section title="Вибір альтернативи" description="Запишіть рішення й обґрунтування. Після другої хвилі його можна звірити з результатом у журналі рішень." id="alt-choice-h">
          <Card>
            <CardContent className="p-5">
              {lastChoice && (
                <p className="mb-4 text-sm">
                  Останнє рішення: <span className="font-medium">{chosen === 'all' ? 'усі три' : chosen ? titleOf(chosen) : '—'}</span>
                  <span className="text-muted-foreground">
                    {' '}
                    · {str(lastChoice, 'user')} · {formatDate(str(lastChoice, 'at', 'created_at'))}
                  </span>
                  {str(lastChoice, 'reason') && <span className="block text-muted-foreground">Причина: {str(lastChoice, 'reason')}</span>}
                </p>
              )}
              {waiting && canEdit ? (
                <DecisionForm
                  projectId={id}
                  gate={waiting.gate}
                  options={options}
                  onDone={() => {
                    void pipe.reload()
                    void decisions.reload()
                  }}
                  submitLabel="Записати вибір"
                />
              ) : waiting ? (
                <p className="text-sm text-muted-foreground">Рішення може ухвалити аналітик або власник проєкту.</p>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Конвеєр зараз не чекає вибору альтернативи. Записати вибір можна, коли він зупиниться на цій точці рішення (екран «Огляд»); щоб переглянути вибір, перезапустіть етап «Альтернативи».
                </p>
              )}
            </CardContent>
          </Card>
        </Section>
      </DataState>
    </>
  )
}
