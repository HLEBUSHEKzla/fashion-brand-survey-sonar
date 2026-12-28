import { ConfirmDialog } from '@/components/ConfirmDialog'
import { RerunHint } from '@/components/BudgetNote'
import { GoldSet } from './GoldSet'
import { useState, type FormEvent } from 'react'
import { Check, Trash2, X } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, list, num, pick, plural, str, textOf, type Loose } from '@/lib/utils'
import { Select } from '@/components/ui/select'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Card, CardContent } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { FragmentLink } from '@/components/quote'

const STATUS: Record<string, string> = {
  draft: 'чернетка',
  proposed: 'запропоновано',
  pending: 'чекає затвердження',
  approved: 'затверджено',
  revised: 'доопрацьовано',
  rejected: 'відхилено',
}

interface Code {
  id: string
  name: string
  definition?: string
  include?: string
  exclude?: string
  example?: string
  family?: string
  origin?: string
  count?: number
  exampleSource?: string
  kappa?: number
  band?: string
  recode?: boolean
  raw: Loose
}

const FAMILY_LABELS: Record<string, string> = {
  PAIN: 'Болі',
  FIT: 'Посадка і розміри',
  WANT: 'Бажання',
  EXPRESS: 'Самовираження',
  PRICE: 'Ціна',
  BARRIER: 'Бар’єри',
  TRIGGER: 'Тригери покупки',
  CHANNEL: 'Канали',
  AD: 'Реклама і маркетинг',
  SEX: 'Сексуалізація',
  KANSEI: 'Kansei-прикметники',
  JTBD: 'JTBD-результати',
  KANO: 'Атрибути Кано',
}

const ORIGIN_LABELS: Record<string, string> = {
  model: 'запропоновано моделлю',
  human: 'додано людиною',
  found: 'знайдено під час кодування',
  deductive: 'дедуктивний',
  inductive: 'індуктивний',
  seed: 'з кодбука-шаблону',
}

function familyOf(c: Loose, id: string): string | undefined {
  const explicit = str(c, 'family', 'group', 'category')
  if (explicit) return explicit
  const prefix = id.includes('_') ? id.split('_')[0] : ''
  return prefix ? (FAMILY_LABELS[prefix] ?? prefix) : undefined
}

function normalizeCode(c: Loose, i: number): Code {
  const id = str(c, 'id', 'code_id', 'key', 'code') ?? String(i)
  const rel = pick<Loose>(c, 'reliability')
  return {
    id,
    name: str(c, 'name', 'label', 'title', 'code') ?? `Код ${i + 1}`,
    definition: str(c, 'definition', 'description'),
    include: str(c, 'when_to_use', 'include', 'inclusion', 'use_when'),
    exclude: str(c, 'when_not_to_use', 'exclude', 'exclusion', 'not_when'),
    example: str(c, 'example', 'examples') ?? (Array.isArray(pick(c, 'examples')) ? textOf(pick(c, 'examples')) : undefined),
    family: familyOf(c, id),
    origin: str(c, 'origin', 'kind', 'source'),
    exampleSource: str(c, 'example_source') || undefined,
    count: num(c, 'respondents', 'count', 'frequency', 'n', 'uses'),
    kappa: rel && typeof rel === 'object' ? num(rel, 'kappa') : undefined,
    band: rel && typeof rel === 'object' ? str(rel, 'band') : undefined,
    recode: rel && typeof rel === 'object' ? pick(rel, 'recode') === true : undefined,
    raw: c,
  }
}

export function CodebookPage() {
  const { id, canEdit } = useProject()
  const cb = useApi(() => api.codebook(id), [id])
  const codes = list<Loose>(pick(cb.data, 'codes') ?? cb.data).map(normalizeCode)
  const status = (str(cb.data, 'status', 'state') ?? '').toLowerCase()
  const version = str(cb.data, 'version', 'version_number')
  const promptVersion = str(cb.data, 'prompt_version')
  const reliability = pick<Loose>(cb.data, 'reliability')
  const alpha = reliability ? num(reliability, 'alpha') : undefined
  const alphaN = reliability ? num(reliability, 'n_fragments') : undefined
  const [editing, setEditing] = useState<Code | null>(null)
  const [deleting, setDeleting] = useState<Code | null>(null)
  const [rerun, setRerun] = useState<{ stage: string; label: string }>()
  const [filter, setFilter] = useState('')
  const shown = codes.filter((c) => !filter || `${c.name} ${c.definition ?? ''} ${c.family ?? ''}`.toLowerCase().includes(filter.toLowerCase()))
  const families = Array.from(new Set(shown.map((c) => c.family ?? 'Інші')))

  return (
    <>
      <PageHeader
        label="Кодбук"
        title="слова, зведені до *сенсів*"
        description="Коди з визначенням, правилами застосування і прикладом. Кодбук затверджує людина."
        method={
          <>
            <p>Дедуктивні коди задає кодбук (JTBD, атрибути Кано, Kansei, болі, бар’єри, тригери). Індуктивні модель пропонує сама, коли фрагмент не вкладається.</p>
            <p>Кожен код зберігається з дослівною цитатою, і програма перевіряє, що ця цитата справді є в тексті — так відсікаються вигадки.</p>
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {canEdit && (
              <Button variant="outline" size="sm" onClick={() => setEditing({ id: '', name: '' } as Code)}>
                Додати код
              </Button>
            )}
            {version && <Badge variant="outline">версія {version}</Badge>}
            {promptVersion && <Badge variant="muted" title="Версія системного промпту">{promptVersion}</Badge>}
            {status && <Badge variant={status === 'approved' ? 'accent' : 'muted'}>{STATUS[status] ?? status}</Badge>}
          </div>
        }
      />
      {rerun && <RerunHint projectId={id} stage={rerun.stage} stageLabel={rerun.label} className="mb-6" />}
      <Tabs defaultValue="codes">
        <TabsList aria-label="Розділи кодбука" className="flex-wrap">
          <TabsTrigger value="codes">Коди</TabsTrigger>
          <TabsTrigger value="codings">Кодування і перевірка цитат</TabsTrigger>
          <TabsTrigger value="gold">Золотий набір</TabsTrigger>
        </TabsList>
        <TabsContent value="codes">
          {alpha !== undefined && (
            <p className="mb-4 text-sm text-muted-foreground">
              Надійність кодування: α Кріппендорфа = <span className="font-medium tabular-nums text-foreground">{alpha.toFixed(3)}</span>
              {alphaN !== undefined && <> на {alphaN} фрагментах повторного кодування</>} ({alpha >= 0.8 ? 'прийнятно, ≥ 0,80' : alpha >= 0.667 ? 'умовно, 0,667–0,80' : 'нижче порогу 0,667'}). Друге кодування робить інша модель.
            </p>
          )}
          <div className="relative mb-6 max-w-sm">
            <Input aria-label="Фільтр кодів" className="" placeholder="Фільтр за назвою або визначенням" value={filter} onChange={(e) => setFilter(e.target.value)} />
          </div>
          <DataState loading={cb.loading} error={cb.error} empty={codes.length === 0} onRetry={cb.reload} emptyHint="Кодбук з’явиться після етапу «Кодбук» — запусти конвеєр.">
            {families.map((fam) => (
              <Section key={fam} title={fam} id={`fam-${fam}`}>
                <div className="grid gap-4 md:grid-cols-2">
                  {shown
                    .filter((c) => (c.family ?? 'Інші') === fam)
                    .map((c) => (
                      <Card key={c.id}>
                        <CardContent className="flex flex-col gap-2 p-5">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="font-serif text-xl italic">{c.name}</h3>
                              <div className="mt-1 flex flex-wrap gap-1">
                                <Badge variant="muted" className="font-mono">{c.id}</Badge>
                                {c.origin && <Badge variant="muted">{ORIGIN_LABELS[c.origin] ?? c.origin}</Badge>}
                                {c.count !== undefined ? (
                                  <Badge variant="outline">{c.count} {plural(c.count, 'людина', 'людини', 'людей')}</Badge>
                                ) : (
                                  <Badge variant="outline" title="Скільки людей про це сказали, стане видно після етапу «Кодування»">ще не пораховано</Badge>
                                )}
                                {c.kappa !== undefined && (
                                  <Badge variant="outline" className={c.recode ? 'border-destructive/40 text-destructive' : ''} title="Каппа Коена між двома кодувальниками">
                                    κ = {c.kappa.toFixed(2)}{c.band ? ` · ${c.band}` : ''}
                                  </Badge>
                                )}
                                {c.recode && <Badge variant="destructive">потребує перекодування</Badge>}
                              </div>
                            </div>
                            {canEdit && (
                              <div className="flex shrink-0 gap-1">
                                <Button variant="ghost" size="sm" onClick={() => setEditing(c)} aria-label={`Редагувати код ${c.name}`}>
                                  Правка
                                </Button>
                                <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-destructive" onClick={() => setDeleting(c)} aria-label={`Видалити код ${c.name}`} title="Видалити код">
                                  <Trash2 aria-hidden />
                                </Button>
                              </div>
                            )}
                          </div>
                          {c.definition && <p className="text-sm">{c.definition}</p>}
                          <dl className="grid gap-1 text-sm">
                            {c.include && (
                              <div>
                                <dt className="inline font-medium">Коли застосовувати: </dt>
                                <dd className="inline text-muted-foreground">{c.include}</dd>
                              </div>
                            )}
                            {c.exclude && (
                              <div>
                                <dt className="inline font-medium">Коли не застосовувати: </dt>
                                <dd className="inline text-muted-foreground">{c.exclude}</dd>
                              </div>
                            )}
                            {c.example && (
                              <div>
                                <dt className="inline font-medium">Приклад: </dt>
                                <dd className="inline font-serif italic">«{c.example}»</dd>
                                {c.exampleSource && <dd className="ml-1 inline font-mono text-xs text-muted-foreground">[{c.exampleSource}]</dd>}
                              </div>
                            )}
                          </dl>
                        </CardContent>
                      </Card>
                    ))}
                </div>
              </Section>
            ))}
          </DataState>
        </TabsContent>
        <TabsContent value="codings">
          <CodingsTable projectId={id} canEdit={canEdit} codeNames={Object.fromEntries(codes.map((c) => [c.id, c.name]))} onChanged={() => setRerun({ stage: 'reliability', label: 'Надійність кодування' })} />
        </TabsContent>
        <TabsContent value="gold">
          <GoldSet projectId={id} canEdit={canEdit} codes={codes.map((c) => ({ id: c.id, name: c.name, family: c.family }))} />
        </TabsContent>
      </Tabs>
      {editing && (
        <EditCodeDialog
          projectId={id}
          code={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            cb.reload()
            setRerun({ stage: 'coding', label: 'Кодування і перевірка цитат' })
          }}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title={`Видалити код «${deleting.name}»?`}
          description="Код зникне з кодбука разом з усіма його призначеннями. Сигнали, що на ньому стоять, оновляться лише після перезапуску кодування."
          confirmLabel="Видалити код"
          destructive
          onConfirm={async () => {
            await api.deleteCode(id, deleting.id)
            cb.reload()
            setRerun({ stage: 'coding', label: 'Кодування і перевірка цитат' })
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}

const REVIEW: Record<string, string> = { accepted: 'прийнято', rejected: 'відхилено' }
const NOTE_KIND: Record<string, string> = { second_coder: 'знайшов лише другий кодувальник', self_check: 'відхилено самоперевіркою', memo: 'нотатка', inductive: 'новий код' }
const CONFIDENCE: Record<string, string> = { '1': 'обидва кодувальники', '0.5': 'лише один кодувальник', '0': 'відхилено самоперевіркою' }

function CodingsTable({ projectId, codeNames, canEdit, onChanged }: { projectId: string; codeNames: Record<string, string>; canEdit: boolean; onChanged: () => void }) {
  const c = useApi(() => api.codings(projectId), [projectId])
  const [adding, setAdding] = useState(false)
  const [reviewFilter, setReviewFilter] = useState('__all__')
  const [err, setErr] = useState<string>()
  async function review(x: Loose, value: string) {
    setErr(undefined)
    try {
      await api.reviewCoding(projectId, str(x, 'id') ?? '', value)
      await c.reload()
      onChanged()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  const items = list<Loose>(c.data, 'assignments', 'codings')
  const notes = arr<Loose>(c.data, 'notes')
  const stats = pick<Loose>(c.data, 'stats')
  const [codeFilter, setCodeFilter] = useState('')
  const [limit, setLimit] = useState(100)
  const shown = items.filter(
    (x) =>
      (!codeFilter || str(x, 'code_id') === codeFilter) &&
      (reviewFilter === '__all__' || (reviewFilter === 'none' ? !str(x, 'review') : reviewFilter === 'human' ? str(x, 'coder') === 'human' : str(x, 'review') === reviewFilter)),
  )
  const codeOptions = [{ value: '__all__', label: 'Усі коди' }, ...Object.entries(codeNames).map(([value, label]) => ({ value, label }))]
  return (
    <DataState loading={c.loading} error={c.error} empty={items.length === 0} onRetry={c.reload} emptyHint="Кодування виконується після затвердження кодбука.">
      <div className="mb-4 flex flex-wrap items-center gap-4">
        {stats && (
          <p className="text-sm text-muted-foreground">
            Призначень: <span className="font-medium text-foreground tabular-nums">{num(stats, 'total') ?? items.length}</span> · цитат знайдено дослівно:{' '}
            <span className="font-medium text-foreground tabular-nums">{num(stats, 'verbatim') ?? '—'}</span> · відхилено як вигадані:{' '}
            <span className="font-medium text-foreground tabular-nums">{num(stats, 'rejected') ?? 0}</span>
          </p>
        )}
        <div className="ml-auto flex flex-wrap gap-2">
          <div className="w-52">
            <Select
              value={reviewFilter}
              onValueChange={setReviewFilter}
              ariaLabel="Фільтр за перевіркою людиною"
              options={[
                { value: '__all__', label: 'Усі призначення' },
                { value: 'none', label: 'Ще не переглянуті' },
                { value: 'accepted', label: 'Прийняті людиною' },
                { value: 'rejected', label: 'Відхилені людиною' },
                { value: 'human', label: 'Додані вручну' },
              ]}
            />
          </div>
          <div className="w-64">
            <Select value={codeFilter || '__all__'} onValueChange={(v) => setCodeFilter(v === '__all__' ? '' : v)} options={codeOptions} ariaLabel="Фільтр за кодом" />
          </div>
          {canEdit && (
            <Button variant="outline" onClick={() => setAdding(true)}>
              Додати кодування
            </Button>
          )}
        </div>
      </div>
      <InlineError message={err} />
      {adding && (
        <AddCodingDialog
          projectId={projectId}
          codeNames={codeNames}
          onClose={() => setAdding(false)}
          onSaved={() => {
            c.reload()
            onChanged()
          }}
        />
      )}
      <Table caption="Призначені коди з цитатами">
        <THead>
          <TR>
            <TH>Фрагмент</TH>
            <TH>Код</TH>
            <TH>Цитата</TH>
            <TH>Позиція</TH>
            <TH>Перевірка цитати</TH>
            <TH>Людина</TH>
          </TR>
        </THead>
        <TBody>
          {shown.slice(0, limit).map((x, i) => {
            const fid = str(x, 'fragment', 'fragment_code', 'fragment_id')
            const ok = pick(x, 'verbatim', 'quote_verified', 'verified')
            const cid = str(x, 'code_id', 'code') ?? ''
            const stance = str(x, 'stance')
            return (
              <TR key={i}>
                <TD className="whitespace-nowrap">{fid ? <FragmentLink id={fid} /> : '—'}</TD>
                <TD>
                  <span>{codeNames[cid] ?? cid}</span>
                  <span className="block font-mono text-xs text-muted-foreground">{cid}</span>
                </TD>
                <TD className="max-w-md font-serif italic">«{str(x, 'quote', 'text') ?? ''}»</TD>
                <TD className="text-muted-foreground">{stance === 'for' ? 'за' : stance === 'against' ? 'проти' : (stance ?? '—')}</TD>
                <TD>
                  {ok === true ? (
                    <span className="inline-flex items-center gap-1 text-[var(--ev-behavior-fg)]">
                      дослівно в тексті
                    </span>
                  ) : ok === false ? (
                    <span className="inline-flex items-center gap-1 text-destructive">
                      не знайдено
                    </span>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                  {pick(x, 'verified_source') === false && <span className="block text-xs text-muted-foreground">джерело — незвірена розшифровка</span>}
                </TD>
                <TD className="whitespace-nowrap">
                  {str(x, 'coder') === 'human' && <Badge variant="muted" className="mb-1">додано вручну</Badge>}
                  {num(x, 'confidence') !== undefined && str(x, 'coder') !== 'human' && <span className="block text-xs text-muted-foreground">{CONFIDENCE[String(num(x, 'confidence'))] ?? `довіра ${num(x, 'confidence')}`}</span>}
                  {str(x, 'review') && <span className={`block text-xs ${str(x, 'review') === 'rejected' ? 'text-destructive' : 'text-[var(--ev-behavior-fg)]'}`}>{REVIEW[str(x, 'review') ?? ''] ?? str(x, 'review')}</span>}
                  {canEdit && str(x, 'id') && (
                    <span className="flex gap-1">
                      {str(x, 'review') !== 'accepted' && (
                        <Button variant="ghost" size="icon" className="size-7" onClick={() => review(x, 'accepted')} aria-label={`Прийняти кодування ${fid} → ${cid}`} title="Прийняти">
                          <Check aria-hidden />
                        </Button>
                      )}
                      {str(x, 'review') !== 'rejected' && (
                        <Button variant="ghost" size="icon" className="size-7" onClick={() => review(x, 'rejected')} aria-label={`Відхилити кодування ${fid} → ${cid}`} title="Відхилити">
                          <X aria-hidden />
                        </Button>
                      )}
                    </span>
                  )}
                </TD>
              </TR>
            )
          })}
        </TBody>
      </Table>
      {shown.length > limit && (
        <div className="mt-4">
          <Button variant="outline" onClick={() => setLimit((l) => l + 200)}>
            Показати ще ({shown.length - limit})
          </Button>
        </div>
      )}
      {notes.length > 0 && (
        <Section
          title="Нотатки кодування"
          description="«Знайшов лише другий кодувальник» — призначення, з яким основний кодувальник не погодився; «відхилено самоперевіркою» — модель сама визнала код сумнівним. Такі призначення не рахуються, доки людина їх не прийме."
          id="coding-notes-h"
        >
          <ul className="flex flex-col divide-y divide-border border-y border-border text-sm">
            {notes.map((n, i) => {
              const kind = str(n, 'kind') ?? ''
              const cid = str(n, 'coding_id', 'id') ?? str(items.find((x) => str(x, 'fragment') === str(n, 'fragment') && (num(x, 'confidence') ?? 1) < 1 && (!str(n, 'code_id') || str(x, 'code_id') === str(n, 'code_id'))), 'id')
              const target = items.find((x) => str(x, 'id') === cid)
              return (
                <li key={i} className="flex flex-wrap items-start gap-2 p-3">
                  {str(n, 'fragment') && <FragmentLink id={str(n, 'fragment') ?? ''} />}
                  <Badge variant="outline">{NOTE_KIND[kind] ?? kind}</Badge>
                  {str(n, 'code_id') && <span className="font-mono text-xs text-muted-foreground">{str(n, 'code_id')}</span>}
                  <span className="flex-1">{str(n, 'note')}</span>
                  {canEdit && cid && (kind === 'second_coder' || kind === 'self_check') && str(target, 'review') !== 'accepted' && (
                    <Button size="sm" variant="outline" onClick={() => review({ id: cid } as Loose, 'accepted')}>
                      Все ж прийняти
                    </Button>
                  )}
                  {str(target, 'review') === 'accepted' && <span className="text-xs text-[var(--ev-behavior-fg)]">прийнято людиною</span>}
                </li>
              )
            })}
          </ul>
        </Section>
      )}
    </DataState>
  )
}

function EditCodeDialog({ projectId, code, onClose, onSaved }: { projectId: string; code: Code; onClose: () => void; onSaved: () => void }) {
  const [name, setName] = useState(code.name)
  const [definition, setDefinition] = useState(code.definition ?? '')
  const [include, setInclude] = useState(code.include ?? '')
  const [exclude, setExclude] = useState(code.exclude ?? '')
  const [example, setExample] = useState(code.example ?? '')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      if (code.id) await api.updateCode(projectId, code.id, { name, definition, include, exclude, example })
      else await api.addCode(projectId, { name, definition, include, exclude, example })
      onSaved()
      onClose()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{code.id ? 'Правка коду' : 'Новий код'}</DialogTitle>
          <DialogDescription>Зміна створює нову версію кодбука; щоб вона вплинула на сигнали, кодування потрібно перезапустити.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Назва" htmlFor="c-name">
            <Input id="c-name" value={name} onChange={(e) => setName(e.target.value)} required />
          </Field>
          <Field label="Визначення" htmlFor="c-def">
            <Textarea id="c-def" value={definition} onChange={(e) => setDefinition(e.target.value)} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Коли застосовувати" htmlFor="c-inc">
              <Textarea id="c-inc" value={include} onChange={(e) => setInclude(e.target.value)} />
            </Field>
            <Field label="Коли не застосовувати" htmlFor="c-exc">
              <Textarea id="c-exc" value={exclude} onChange={(e) => setExclude(e.target.value)} />
            </Field>
          </div>
          <Field label="Приклад" htmlFor="c-ex">
            <Textarea id="c-ex" value={example} onChange={(e) => setExample(e.target.value)} className="min-h-[60px]" />
          </Field>
          <InlineError message={error} />
          <DialogFooter>
            <Button variant="outline" onClick={onClose}>
              Скасувати
            </Button>
            <Button type="submit" disabled={pending || !name.trim()}>
              {pending ? 'Зберігаємо…' : 'Зберегти'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function AddCodingDialog({ projectId, codeNames, onClose, onSaved }: { projectId: string; codeNames: Record<string, string>; onClose: () => void; onSaved: () => void }) {
  const [fragment, setFragment] = useState('')
  const [codeId, setCodeId] = useState('')
  const [quote, setQuote] = useState('')
  const [stance, setStance] = useState('for')
  return (
    <ConfirmDialog
      title="Додати кодування вручну"
      description="Цитата має бути дослівним уривком з фрагмента — інакше сервер її відхилить."
      confirmLabel="Додати"
      onConfirm={async () => {
        if (!fragment.trim() || !codeId || quote.trim().length < 3) throw new Error('Заповни фрагмент, код і цитату')
        await api.addCoding(projectId, { fragment: fragment.trim(), code_id: codeId, quote: quote.trim(), stance })
        onSaved()
      }}
      onClose={onClose}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Код фрагмента" htmlFor="ac-frag" hint="Напр., I03-008 — видно на екрані «Дані».">
          <Input id="ac-frag" value={fragment} onChange={(e) => setFragment(e.target.value)} className="font-mono" />
        </Field>
        <Field label="Позиція" htmlFor="ac-stance">
          <Select
            id="ac-stance"
            value={stance}
            onValueChange={setStance}
            options={[
              { value: 'for', label: 'За (підтверджує код)' },
              { value: 'against', label: 'Проти (суперечить)' },
            ]}
          />
        </Field>
      </div>
      <Field label="Код" htmlFor="ac-code">
        <Select id="ac-code" value={codeId} onValueChange={setCodeId} options={Object.entries(codeNames).map(([value, label]) => ({ value, label: `${label} (${value})` }))} />
      </Field>
      <Field label="Дослівна цитата" htmlFor="ac-quote">
        <Textarea id="ac-quote" value={quote} onChange={(e) => setQuote(e.target.value)} className="min-h-[70px]" />
      </Field>
    </ConfirmDialog>
  )
}
