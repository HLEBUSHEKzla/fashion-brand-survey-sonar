import { CriteriaCard, ExtraResults, PilotIssues, QuestionnaireActions, QuestionnaireEditor, SemanticTarget } from './Wave2Extras'
import { useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Copy, FlaskConical, Upload } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { AutoView } from '@/components/AutoView'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { PriceChart } from './PriceChart'

const KANO_CAT: Record<string, { label: string; hint: string }> = {
  A: { label: 'Привабливий', hint: 'захоплює, але його відсутність не розчаровує' },
  O: { label: 'Одновимірний', hint: 'чим краще, тим більше задоволення' },
  M: { label: 'Обов’язковий', hint: 'без нього розчарування, наявність сприймається як норма' },
  I: { label: 'Байдужий', hint: 'не впливає на задоволення' },
  R: { label: 'Зворотний', hint: 'частина людей не хоче цієї властивості' },
  Q: { label: 'Сумнівний', hint: 'суперечливі відповіді' },
}

function SignalRef({ k }: { k?: string }) {
  const { id } = useProject()
  if (!k) return null
  return (
    <Link to={`/projects/${id}/signals#signal-${k}`} className="font-mono text-xs text-primary hover:underline">
      {k}
    </Link>
  )
}

function questionnaireText(q: Loose): string {
  const out: string[] = []
  if (str(q, 'intro')) out.push(str(q, 'intro') ?? '', '')
  const kano = arr<Loose>(q, 'kano')
  if (kano.length) {
    out.push('## Модель Кано (варіанти: подобається / так і має бути / байдуже / можу змиритися / не подобається)')
    kano.forEach((k) => out.push(`${str(k, 'id')}a. ${str(k, 'functional')}`, `${str(k, 'id')}b. ${str(k, 'dysfunctional')}`))
    out.push('')
  }
  const items = arr<Loose>(q, 'maxdiff_items')
  const tasks = arr<unknown[]>(q, 'maxdiff_tasks')
  if (tasks.length) {
    out.push('## MaxDiff: у кожному наборі оберіть найважливіше і найменш важливе')
    const itemText = (idx: unknown) => str(items.find((i) => str(i, 'id') === textOf(idx)), 'text') ?? textOf(idx)
    tasks.forEach((t, i) => out.push(`Набір ${i + 1}: ${(Array.isArray(t) ? t : []).map(itemText).join(' · ')}`))
    out.push('')
  }
  const price = arr<Loose>(q, 'price_questions')
  if (price.length) {
    out.push(`## Ціна: ${str(q, 'price_product') ?? ''}`)
    price.forEach((p) => out.push(`- ${str(p, 'text')}`))
  }
  return out.join('\n')
}

export function Wave2Page() {
  const { id, canEdit } = useProject()
  const w = useApi(() => api.wave2(id), [id])
  const q = (pick<Loose>(w.data, 'questionnaire', 'survey') ?? {}) as Loose
  const [fresh, setFresh] = useState<{ data: Loose; synthetic: boolean } | undefined>()
  const rawResults = (fresh?.data ? (pick<Loose>(fresh.data, 'results') ?? fresh.data) : pick<Loose>(w.data, 'results', 'analysis')) as Loose | undefined
  const results = rawResults && typeof rawResults === 'object' && Object.keys(rawResults).length > 0 ? rawResults : undefined
  const synthetic = fresh?.synthetic ?? Boolean(pick(results, 'synthetic', 'is_synthetic', 'demo'))
  const [copied, setCopied] = useState(false)
  const [editing, setEditing] = useState(false)
  const kano = arr<Loose>(q, 'kano')
  const items = arr<Loose>(q, 'maxdiff_items')
  const tasks = arr<unknown[]>(q, 'maxdiff_tasks')
  const priceQs = arr<Loose>(q, 'price_questions')
  const csvCols = arr<unknown>(q, 'csv_columns').map(textOf)
  const hasQ = kano.length > 0 || items.length > 0 || priceQs.length > 0

  async function copy() {
    try {
      await navigator.clipboard.writeText(questionnaireText(q))
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      /* ignore */
    }
  }

  return (
    <>
      <PageHeader
        title="Друга хвиля"
        description="Анкета, яка перевіряє альтернативи на більшій вибірці: парні питання Кано, MaxDiff і цінова чутливість за Van Westendorp."
        method={
          <>
            <p>Кано: категорію атрибута визначає таблиця відповідей на функціональне й дисфункціональне питання; CS+ / CS− — коефіцієнти задоволення й незадоволення (Berger та ін.) з бутстреп-інтервалами.</p>
            <p>MaxDiff: оцінка «кращий мінус гірший» з поправкою на частоту показів. Van Westendorp: діапазон прийнятних цін з чотирьох кривих.</p>
            <p>Результати живих людей замінюють попередні оцінки виміряними і можуть підняти сигнал до рівня «перевірено поведінкою». Синтетичні відповіді для цього не годяться.</p>
          </>
        }
        actions={
          hasQ && (
            <Button variant="outline" onClick={copy}>
              <Copy aria-hidden /> {copied ? 'Скопійовано' : 'Копіювати текст анкети'}
            </Button>
          )
        }
      />
      <span aria-live="polite" className="sr-only">
        {copied ? 'Текст анкети скопійовано' : ''}
      </span>
      <DataState loading={w.loading} error={w.error} empty={!hasQ} onRetry={w.reload} emptyHint="Анкета генерується на останньому етапі конвеєра — після вибору альтернативи.">
        <QuestionnaireActions projectId={id} canEdit={canEdit} onEdit={() => setEditing(true)} onPiloted={w.reload} />
        {editing && <QuestionnaireEditor projectId={id} q={q} onClose={() => setEditing(false)} onSaved={w.reload} />}
        <CriteriaCard projectId={id} q={q} canEdit={canEdit} locked={Boolean(results) && !synthetic} onSaved={w.reload} />
        {str(q, 'intro') && <p className="mb-8 max-w-3xl font-serif text-lg italic">{str(q, 'intro')}</p>}
        <PilotIssues q={q} />

        {kano.length > 0 && (
          <Section title="Модель Кано" description="Для кожної властивості — пара питань: якщо вона є і якщо її немає." id="kano-q-h">
            <Table caption="Питання Кано">
              <THead>
                <TR>
                  <TH>ID</TH>
                  <TH>Властивість</TH>
                  <TH>Функціональне</TH>
                  <TH>Дисфункціональне</TH>
                  <TH>Сигнал</TH>
                </TR>
              </THead>
              <TBody>
                {kano.map((k, i) => (
                  <TR key={str(k, 'id') ?? i}>
                    <TD className="font-mono text-xs">{str(k, 'id')}</TD>
                    <TD className="font-medium">{str(k, 'feature')}</TD>
                    <TD className="text-muted-foreground">{str(k, 'functional')}</TD>
                    <TD className="text-muted-foreground">{str(k, 'dysfunctional')}</TD>
                    <TD>
                      <SignalRef k={str(k, 'source_key')} />
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </Section>
        )}

        {items.length > 0 && (
          <Section title="MaxDiff" description={`${items.length} властивостей у ${tasks.length} наборах: у кожному людина обирає найважливіше і найменш важливе.`} id="md-q-h">
            <ul className="grid gap-2 sm:grid-cols-2">
              {items.map((it, i) => (
                <li key={str(it, 'id') ?? i} className="flex items-baseline gap-3 rounded-md border border-border px-3 py-2 text-sm">
                  <span className="font-mono text-xs text-muted-foreground">{str(it, 'id')}</span>
                  <span className="flex-1">{str(it, 'text')}</span>
                  <SignalRef k={str(it, 'source_key')} />
                </li>
              ))}
            </ul>
          </Section>
        )}

        {priceQs.length > 0 && (
          <Section title="Цінова чутливість (Van Westendorp)" description={str(q, 'price_product') ? `Продукт: ${str(q, 'price_product')}` : undefined} id="price-q-h">
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              {priceQs.map((p, i) => (
                <li key={str(p, 'id') ?? i}>{str(p, 'text')}</li>
              ))}
            </ol>
          </Section>
        )}

        {arr<Loose>(q, 'needs').length > 0 && (
          <Section title="Потреби: важливість і задоволеність" description="Кожну потребу людина оцінює двічі (1–5): наскільки важливо і наскільки добре закрито зараз." id="needs-q-h">
            <ul className="grid gap-2 sm:grid-cols-2">
              {arr<Loose>(q, 'needs').map((it, i) => (
                <li key={str(it, 'id') ?? i} className="flex items-baseline gap-3 rounded-md border border-border px-3 py-2 text-sm">
                  <span className="font-mono text-xs text-muted-foreground">{str(it, 'id')}</span>
                  <span className="flex-1">{str(it, 'text')}</span>
                  <SignalRef k={str(it, 'source_key')} />
                </li>
              ))}
            </ul>
          </Section>
        )}
        <SemanticTarget projectId={id} q={q} canEdit={canEdit} onSaved={w.reload} />

        {csvCols.length > 0 && (
          <details className="mb-10 rounded-md border border-border px-4 py-3 text-sm">
            <summary className="cursor-pointer font-medium">Колонки CSV для завантаження результатів ({csvCols.length})</summary>
            <p className="mt-2 break-words font-mono text-xs text-muted-foreground">{csvCols.join(', ')}</p>
          </details>
        )}
      </DataState>

      {canEdit && hasQ && <ResultsUpload projectId={id} onResult={(data, isSynthetic) => setFresh({ data, synthetic: isSynthetic })} />}

      {results && <Results results={results} synthetic={synthetic} />}
    </>
  )
}

function Results({ results, synthetic }: { results: Loose; synthetic: boolean }) {
  const kano = arr<Loose>(results, 'kano')
  const md = arr<Loose>(results, 'maxdiff')
  const vw = pick<Loose>(results, 'van_westendorp', 'price')
  const n = num(results, 'n')
  const maxScore = Math.max(1, ...md.map((m) => num(m, 'score_100') ?? 0))
  const known = new Set(['n', 'kano', 'maxdiff', 'van_westendorp', 'price', 'synthetic', 'is_synthetic', 'demo', 'quality', 'opportunity', 'semantic'])
  const rest = Object.fromEntries(Object.entries(results).filter(([k]) => !known.has(k)))
  const range = vw ? arr<number>(vw, 'acceptable_range') : []
  return (
    <section aria-labelledby="w2-res-h" className="mb-10">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <h2 id="w2-res-h" className="text-lg font-semibold">
          Розрахунки
        </h2>
        {n !== undefined && <Badge variant="outline">n = {n}</Badge>}
        {synthetic && (
          <Badge className="border-transparent bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)]">
            <FlaskConical className="size-3.5" aria-hidden /> синтетичні дані для демо
          </Badge>
        )}
      </div>
      {synthetic && (
        <p role="note" className="mb-6 flex items-center gap-2 rounded-md border-2 border-[var(--ev-signal-fg)]/50 bg-[var(--ev-signal-bg)] px-4 py-3 text-sm font-medium text-[var(--ev-signal-fg)]">
          <FlaskConical className="size-5 shrink-0" aria-hidden />
          Синтетичні дані, на рівні доказовості не впливають. Відповіді згенеровано програмно лише для показу розрахунків.
        </p>
      )}
      <ExtraResults results={results} />

      {kano.length > 0 && (
        <Section title="Кано: категорії властивостей" id="kano-r-h">
          <Table caption="Результати Кано">
            <THead>
              <TR>
                <TH>Властивість</TH>
                <TH>Категорія</TH>
                <TH>Розподіл A/O/M/I/R/Q</TH>
                <TH className="text-right">CS+ (95% ДІ)</TH>
                <TH className="text-right">CS− (95% ДІ)</TH>
              </TR>
            </THead>
            <TBody>
              {kano.map((k, i) => {
                const cat = str(k, 'category') ?? ''
                const counts = pick<Loose>(k, 'counts') ?? {}
                const ciP = arr<number>(k, 'cs_plus_ci')
                const ciM = arr<number>(k, 'cs_minus_ci')
                return (
                  <TR key={str(k, 'id') ?? i}>
                    <TD>
                      <span className="font-medium">{str(k, 'feature')}</span>
                      <span className="block font-mono text-xs text-muted-foreground">{str(k, 'id')}</span>
                    </TD>
                    <TD>
                      <span title={KANO_CAT[cat]?.hint}>{KANO_CAT[cat]?.label ?? cat}</span>
                      {pick(k, 'tie') === true && <span className="block text-xs text-[var(--ev-signal-fg)]">нічия між категоріями</span>}
                      {pick(k, 'needs_review') === true && <span className="block text-xs text-destructive">потребує перегляду</span>}
                      {pick(k, 'significant') === false && <span className="block text-xs text-[var(--ev-signal-fg)]">відрив від другої категорії статистично незначущий</span>}
                    </TD>
                    <TD className="font-mono text-xs tabular-nums text-muted-foreground">{['A', 'O', 'M', 'I', 'R', 'Q'].map((c) => counts[c] ?? 0).join(' / ')}</TD>
                    <TD className="text-right tabular-nums">
                      {num(k, 'cs_plus')?.toFixed(2) ?? '—'}
                      {ciP.length === 2 && <span className="block text-xs text-muted-foreground">{ciP[0].toFixed(2)}…{ciP[1].toFixed(2)}</span>}
                    </TD>
                    <TD className="text-right tabular-nums">
                      {num(k, 'cs_minus')?.toFixed(2) ?? '—'}
                      {ciM.length === 2 && <span className="block text-xs text-muted-foreground">{ciM[0].toFixed(2)}…{ciM[1].toFixed(2)}</span>}
                    </TD>
                  </TR>
                )
              })}
            </TBody>
          </Table>
        </Section>
      )}

      {md.length > 0 && (
        <Section title="MaxDiff: відносна важливість" description="Оцінка (кращий − гірший) / покази, у шкалі 0–100." id="md-r-h">
          <ol className="flex flex-col gap-2">
            {md.map((m, i) => {
              const sc = num(m, 'score_100') ?? (num(m, 'score') ?? 0) * 100
              return (
                <li key={str(m, 'id') ?? i} className="grid grid-cols-[2rem_minmax(0,14rem)_1fr_3.5rem] items-center gap-3 text-sm">
                  <span className="tabular-nums text-muted-foreground">{num(m, 'rank') ?? i + 1}</span>
                  <span className="truncate" title={str(m, 'text')}>
                    {str(m, 'text')}
                  </span>
                  <span className="h-3 rounded-sm bg-primary/40" style={{ width: `${Math.max(0, (sc / maxScore) * 100)}%` }} aria-hidden />
                  <span className="text-right tabular-nums" title={`краще ${num(m, 'best') ?? '—'}, гірше ${num(m, 'worst') ?? '—'}, показів ${num(m, 'shown') ?? '—'}`}>
                    {sc.toFixed(1)}
                    {arr<number>(m, 'ci').length === 2 && (
                      <span className="block text-[10px] text-muted-foreground">
                        {arr<number>(m, 'ci')[0].toFixed(0)}…{arr<number>(m, 'ci')[1].toFixed(0)}
                      </span>
                    )}
                  </span>
                </li>
              )
            })}
          </ol>
        </Section>
      )}

      {vw && (
        <Section title="Ціна: Van Westendorp" id="vw-r-h">
          <div className="mb-4 grid gap-3 sm:grid-cols-4">
            {[
              ['pmc', 'Нижня межа (PMC)'],
              ['opp', 'Оптимальна ціна (OPP)'],
              ['ipp', 'Байдужа ціна (IPP)'],
              ['pme', 'Верхня межа (PME)'],
            ].map(([k, label]) => (
              <Card key={k}>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">{label}</p>
                  <p className="mt-1 font-serif text-2xl font-semibold tabular-nums">{num(vw, k) !== undefined ? `${Math.round(num(vw, k) ?? 0)} грн` : '—'}</p>
                  {arr<number>(pick(vw, 'ci') ?? {}, k).length === 2 && (
                    <p className="text-xs text-muted-foreground">
                      95% ДІ {Math.round(arr<number>(pick(vw, 'ci') ?? {}, k)[0])}–{Math.round(arr<number>(pick(vw, 'ci') ?? {}, k)[1])} грн
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
          {range.length === 2 && (
            <p className="mb-4 text-sm">
              Діапазон прийнятних цін:{' '}
              <span className="font-medium">
                {Math.round(range[0])}–{Math.round(range[1])} грн
              </span>
            </p>
          )}
          {pick(vw, 'curves') !== undefined && (
            <Card>
              <CardContent className="p-5">
                <PriceChart curves={pick<Loose>(vw, 'curves') ?? {}} marks={{ pmc: num(vw, 'pmc'), opp: num(vw, 'opp'), ipp: num(vw, 'ipp'), pme: num(vw, 'pme') }} />
              </CardContent>
            </Card>
          )}
        </Section>
      )}

      {Object.keys(rest).length > 0 && (
        <Card>
          <CardContent className="p-5">
            <AutoView data={rest} />
          </CardContent>
        </Card>
      )}
    </section>
  )
}

function ResultsUpload({ projectId, onResult }: { projectId: string; onResult: (r: Loose, synthetic: boolean) => void }) {
  const ref = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState<'upload' | 'demo'>()
  async function submit(e: FormEvent) {
    e.preventDefault()
    const f = ref.current?.files?.[0]
    if (!f) return setError('Оберіть CSV-файл')
    setPending('upload')
    setError(undefined)
    try {
      onResult(await api.wave2Results(projectId, f), false)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(undefined)
    }
  }
  async function demo() {
    setPending('demo')
    setError(undefined)
    try {
      onResult(await api.wave2DemoResults(projectId), true)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(undefined)
    }
  }
  return (
    <Card className="mb-10">
      <CardHeader>
        <CardTitle as="h2" className="flex items-center gap-2">
          <Upload className="size-4" aria-hidden /> Результати другої хвилі
        </CardTitle>
        <CardDescription>CSV з відповідями (експорт з Google Forms у колонки вище). Після завантаження бекенд перерахує Кано, MaxDiff і ціни.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <Field label="CSV-файл" htmlFor="w2-csv" className="flex-1">
            <Input id="w2-csv" ref={ref} type="file" accept=".csv,text/csv" />
          </Field>
          <Button type="submit" disabled={!!pending}>
            {pending === 'upload' ? 'Рахуємо…' : 'Завантажити і порахувати'}
          </Button>
        </form>
        <div className="flex flex-col gap-2 border-t border-border pt-4 sm:flex-row sm:items-center">
          <Button variant="outline" onClick={demo} disabled={!!pending}>
            <FlaskConical aria-hidden /> {pending === 'demo' ? 'Генеруємо…' : 'Згенерувати синтетичні відповіді для демо'}
          </Button>
          <p className="text-xs text-muted-foreground">Програмно згенеровані відповіді, лише щоб показати розрахунки. Не замінюють живих респондентів.</p>
        </div>
        <InlineError message={error} />
      </CardContent>
    </Card>
  )
}
