import { ClosedAnswers } from './ClosedAnswers'
import { PasteInterviewCard, FragmentEdit, DataQuality } from './DataExtras'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { RerunHint } from '@/components/BudgetNote'
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, list, num, pick, plural, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Field, Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { sourceTypeLabel } from '@/components/quote'

const ROLE_OPTIONS = [
  { value: 'interviewer', label: 'Інтерв’юер' },
  { value: 'respondent', label: 'Респондент' },
  { value: 'other', label: 'Інше / ігнорувати' },
]

const SOURCE_OPTIONS = [
  { value: '__all__', label: 'Усі типи джерел' },
  { value: 'form', label: 'Форми' },
  { value: 'interview', label: 'Інтерв’ю' },
  { value: 'transcript', label: 'Розшифровки аудіо' },
]

const ACCEPT = '.csv,.txt,.docx,.srt,.vtt,.json'

function fmtTime(sec: number | undefined): string {
  if (sec === undefined) return '?'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}

/** Підсвічує слова з низькою впевненістю розпізнавання (якщо сервіс її віддав). */
function withLowConfidence(text: string, low: unknown[]): ReactNode {
  const words = low.map((w) => (typeof w === 'string' ? w : (str(w, 'word', 'text') ?? ''))).filter((w) => w.length > 1)
  if (!words.length) return text
  const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const re = new RegExp(`(${escaped.join('|')})`, 'gi')
  return text.split(re).map((part, i) =>
    i % 2 === 1 ? (
      <mark key={i} className="rounded-sm bg-[var(--ev-signal-bg)] px-0.5 text-[var(--ev-signal-fg)]" title="Низька впевненість розпізнавання">
        {part}
      </mark>
    ) : (
      part
    ),
  )
}

function isTranscript(r: Loose): boolean {
  const s = (str(r, 'source_type', 'source', 'kind') ?? '').toLowerCase()
  const roles = pick<Loose>(r, 'speaker_roles')
  return s.includes('transcript') || s.includes('audio') || arr(r, 'speakers', 'speaker_labels').length > 0 || (!!roles && typeof roles === 'object' && Object.keys(roles).length > 0)
}

export function DataPage() {
  const { id, canEdit } = useProject()
  const resp = useApi(() => api.respondents(id), [id])
  const respondents = list<Loose>(resp.data, 'respondents')
  const [mapping, setMapping] = useState<Loose | null>(null)
  const [showAll, setShowAll] = useState(false)
  const [rerun, setRerun] = useState<{ stage: string; label: string }>()
  const [fragKey, setFragKey] = useState(0)
  const [srcFilter, setSrcFilter] = useState('__all__')
  const filtered = respondents.filter((r) => srcFilter === '__all__' || (str(r, 'source_type') ?? '') === srcFilter)
  const visible = showAll ? filtered : filtered.slice(0, 12)
  const bySource = respondents.reduce<Record<string, number>>((acc, r) => {
    const k = str(r, 'source_type') ?? '?'
    acc[k] = (acc[k] ?? 0) + 1
    return acc
  }, {})

  return (
    <>
      <PageHeader
        label="Дані"
        title="що люди *сказали*"
        description="Форми, письмові інтерв’ю та готові розшифровки аудіо, зроблені стороннім сервісом. Усе знеособлюється до відправки в модель."
        method={
          <>
            <p>У MVP Сонар сам аудіо не розпізнає: завантаж готову розшифровку (txt, docx, srt, vtt або JSON із сегментами) з будь-якого сервісу.</p>
            <p>Якщо сервіс розмітив дикторів, зістав мітки («Speaker 1») з ролями. Кодуються лише репліки респондента.</p>
            <p>Цитата з незвіреної розшифровки не може бути єдиною опорою сигналу рівня «підтверджено». Позначку «звірено з аудіо» ставить людина після вибіркового прослуховування.</p>
          </>
        }
      />

      {canEdit && (
        <div className="mb-10 grid gap-4 md:grid-cols-2">
          <UploadCard projectId={id} onDone={resp.reload} />
          <SheetsCard projectId={id} onDone={resp.reload} />
          <div className="md:col-span-2">
            <PasteInterviewCard projectId={id} onDone={resp.reload} />
          </div>
        </div>
      )}
      {rerun && <RerunHint projectId={id} stage={rerun.stage} stageLabel={rerun.label} className="mb-6" />}

      <DataQuality projectId={id} refreshKey={resp.data} />
      <ClosedAnswers projectId={id} refreshKey={resp.data} />

      <Section
        title="Респонденти"
        description={`Усього ${respondents.length}: ${Object.entries(bySource).map(([k, n]) => `${sourceTypeLabel(k)} ${n}`).join(', ') || '—'}. Для розшифровок — позначка «звірено з аудіо» і ролі дикторів.`}
        id="resp-h"
        actions={
          respondents.length > 0 && (
            <div className="w-56">
              <Select value={srcFilter} onValueChange={setSrcFilter} options={SOURCE_OPTIONS} ariaLabel="Фільтр респондентів за типом джерела" />
            </div>
          )
        }
      >
        <DataState loading={resp.loading} error={resp.error} empty={respondents.length === 0} onRetry={resp.reload} emptyHint="Завантаж файли вище або демо-набір на сторінці проєктів.">
          <Table caption="Респонденти">
            <THead>
              <TR>
                <TH>Код</TH>
                <TH>Джерело</TH>
                <TH>Сегмент</TH>
                <TH className="text-right">Фрагментів</TH>
                <TH>Звірено з аудіо</TH>
                <TH>
                  <span className="sr-only">Дії</span>
                </TH>
              </TR>
            </THead>
            <TBody>
              {visible.map((r, i) => (
                <RespondentRow key={str(r, 'id') ?? i} r={r} projectId={id} canEdit={canEdit} onMap={() => setMapping(r)} onChanged={resp.reload} onDeleted={() => {
                  resp.reload()
                  setFragKey((k) => k + 1)
                  setRerun({ stage: 'codebook', label: 'Кодбук' })
                }} />
              ))}
            </TBody>
          </Table>
          {filtered.length > 12 && (
            <div className="mt-3">
              <Button variant="outline" size="sm" onClick={() => setShowAll((v) => !v)} aria-expanded={showAll}>
                {showAll ? 'Згорнути' : `Показати всіх (${filtered.length})`}
              </Button>
            </div>
          )}
        </DataState>
      </Section>

      <FragmentsSection
        key={fragKey}
        canEdit={canEdit}
        onEdited={() => setRerun({ stage: 'coding', label: 'Кодування і перевірка цитат' })} projectId={id} respondents={respondents} />

      {mapping && <SpeakerDialog projectId={id} r={mapping} onClose={() => setMapping(null)} onSaved={resp.reload} />}
    </>
  )
}

function RespondentRow({ r, projectId, canEdit, onMap, onChanged, onDeleted }: { r: Loose; projectId: string; canEdit: boolean; onMap: () => void; onChanged: () => void; onDeleted: () => void }) {
  const [deleting, setDeleting] = useState(false)
  const rid = str(r, 'id', 'respondent_id', 'code') ?? ''
  const code = str(r, 'code', 'label', 'pseudonym', 'name') ?? rid
  const [verified, setVerified] = useState<boolean>(Boolean(pick(r, 'transcript_verified', 'verified')))
  const [err, setErr] = useState<string>()
  const transcript = isTranscript(r)
  const service = str(r, 'service', 'transcription_service', 'provider') ?? str(pick(r, 'meta', 'metadata') ?? {}, 'service')

  async function toggle(v: boolean) {
    setVerified(v)
    setErr(undefined)
    try {
      await api.patchRespondent(projectId, rid, { transcript_verified: v })
      onChanged()
    } catch (e) {
      setVerified(!v)
      setErr((e as Error).message)
    }
  }

  return (
    <TR>
      <TD className="font-mono text-xs">{code}</TD>
      <TD>
        <span>{sourceTypeLabel(str(r, 'source_type', 'source', 'kind'))}</span>
        {(service || str(r, 'source_file')) && (
          <span className="block text-xs text-muted-foreground">
            {[str(r, 'source_file'), service && `сервіс: ${service}`].filter(Boolean).join(' · ')}
          </span>
        )}
      </TD>
      <TD className="text-muted-foreground">{str(r, 'segment') ?? '—'}</TD>
      <TD className="text-right tabular-nums">{num(r, 'fragments', 'fragment_count', 'fragments_count', 'n_fragments') ?? '—'}</TD>
      <TD>
        {transcript ? (
          <div className="flex items-center gap-2">
            <Switch checked={verified} onCheckedChange={toggle} disabled={!canEdit} aria-label={`Розшифровку ${code} звірено з аудіо`} />
            <span className="text-xs text-muted-foreground">{verified ? 'звірено' : 'не звірено'}</span>
            {err && <span role="alert" className="text-xs text-destructive">{err}</span>}
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">н/з</span>
        )}
      </TD>
      <TD className="text-right">
        <div className="flex justify-end gap-1">
          {transcript && canEdit && (
            <Button variant="outline" size="sm" onClick={onMap}>
              Диктори
            </Button>
          )}
          {canEdit && (
            <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-destructive" onClick={() => setDeleting(true)} aria-label={`Видалити респондента ${code}`} title="Видалити респондента">
              <Trash2 aria-hidden />
            </Button>
          )}
        </div>
        {deleting && (
          <ConfirmDialog
            title={`Видалити респондента ${code}?`}
            description="Буде видалено всі фрагменти й кодування цієї людини (наприклад, якщо вона відкликала згоду або відповідь визнано недійсною). Відновити не вийде — лише завантажити файл повторно."
            confirmLabel="Видалити"
            destructive
            typeToConfirm={code}
            onConfirm={async () => {
              await api.deleteRespondent(projectId, rid)
              onDeleted()
            }}
            onClose={() => setDeleting(false)}
          />
        )}
      </TD>
    </TR>
  )
}

function SpeakerDialog({ projectId, r, onClose, onSaved }: { projectId: string; r: Loose; onClose: () => void; onSaved: () => void }) {
  const rid = str(r, 'id', 'respondent_id', 'code') ?? ''
  const existing = (pick<Loose>(r, 'speaker_roles') ?? {}) as Record<string, string>
  const labels = Array.from(new Set([...arr<unknown>(r, 'speakers', 'speaker_labels').map(textOf), ...Object.keys(existing)])).filter(Boolean)
  const [roles, setRoles] = useState<Record<string, string>>(() => ({ ...existing }))
  const [extra, setExtra] = useState('')
  const [allLabels, setAllLabels] = useState<string[]>(labels.length ? labels : ['Speaker 1', 'Speaker 2'])
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function save() {
    setPending(true)
    setError(undefined)
    try {
      await api.patchRespondent(projectId, rid, { speaker_roles: roles })
      onSaved()
      onClose()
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
          <DialogTitle>Диктори: {str(r, 'code', 'label') ?? rid}</DialogTitle>
          <DialogDescription>Зістав мітки дикторів зі сервісу розпізнавання з ролями. Кодуються лише репліки респондента; питання інтерв’юера лишаються контекстом.</DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-3">
          {allLabels.map((l) => (
            <div key={l} className="grid grid-cols-[1fr_200px] items-center gap-3">
              <Label htmlFor={`spk-${l}`} className="font-mono text-xs">
                {l}
              </Label>
              <Select id={`spk-${l}`} value={roles[l] ?? ''} onValueChange={(v) => setRoles((x) => ({ ...x, [l]: v }))} options={ROLE_OPTIONS} placeholder="Роль…" ariaLabel={`Роль для ${l}`} />
            </div>
          ))}
          <div className="flex gap-2">
            <Input aria-label="Нова мітка диктора" placeholder="Інша мітка, напр. SPEAKER_02" value={extra} onChange={(e) => setExtra(e.target.value)} />
            <Button
              variant="outline"
              onClick={() => {
                if (extra.trim() && !allLabels.includes(extra.trim())) setAllLabels((a) => [...a, extra.trim()])
                setExtra('')
              }}
            >
              Додати
            </Button>
          </div>
        </div>
        <InlineError message={error} />
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Скасувати
          </Button>
          <Button onClick={save} disabled={pending}>
            {pending ? 'Зберігаємо…' : 'Зберегти ролі'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function UploadCard({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const ref = useRef<HTMLInputElement>(null)
  const [service, setService] = useState('')
  const [pending, setPending] = useState(false)
  const [results, setResults] = useState<string[]>([])
  const [error, setError] = useState<string>()

  async function submit(e: FormEvent) {
    e.preventDefault()
    const files = Array.from(ref.current?.files ?? [])
    if (!files.length) return setError('Обери хоча б один файл')
    setPending(true)
    setError(undefined)
    const out: string[] = []
    for (const f of files) {
      try {
        const res = await api.uploadFile(projectId, f, service.trim() ? { service: service.trim() } : undefined)
        const n = num(res, 'fragments', 'fragments_created', 'n_fragments', 'count')
        out.push(`✓ ${f.name}${n !== undefined ? ` — ${n} ${plural(n, 'фрагмент', 'фрагменти', 'фрагментів')}` : ''}.${minorsNote(res)}`)
      } catch (err) {
        out.push(`✗ ${f.name}: ${(err as Error).message}`)
      }
    }
    setResults(out)
    setPending(false)
    if (ref.current) ref.current.value = ''
    onDone()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">
          Завантажити файли
        </CardTitle>
        <CardDescription>CSV форм, txt/docx інтерв’ю, готові розшифровки srt, vtt або JSON із сегментами (з будь-якого сервісу розпізнавання).</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Файли" htmlFor="files">
            <Input id="files" ref={ref} type="file" multiple accept={ACCEPT} />
          </Field>
          <Field label="Сервіс розшифровки (для аудіо, необов’язково)" htmlFor="svc">
            <Input id="svc" value={service} onChange={(e) => setService(e.target.value)} placeholder="Напр., сторонній сервіс X" />
          </Field>
          <InlineError message={error} />
          <div>
            <Button type="submit" disabled={pending}>
              {pending ? 'Завантажуємо…' : 'Завантажити'}
            </Button>
          </div>
          {results.length > 0 && (
            <ul aria-live="polite" className="space-y-0.5 text-sm">
              {results.map((r, i) => (
                <li key={i} className={r.startsWith('✗') ? 'text-destructive' : ''}>
                  {r}
                </li>
              ))}
            </ul>
          )}
        </form>
      </CardContent>
    </Card>
  )
}

function minorsNote(res: unknown) {
  const n = num(res, 'minors_skipped') ?? 0
  return n > 0 ? ` Не збережено анкет від людей до 18 років: ${n}.` : ''
}

function SheetsCard({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const [url, setUrl] = useState('')
  const [pending, setPending] = useState(false)
  const [msg, setMsg] = useState<string>()
  const [error, setError] = useState<string>()
  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      const res = await api.importSheet(projectId, url.trim())
      const n = num(res, 'rows', 'respondents', 'imported', 'count')
      setMsg(`Імпортовано${n !== undefined ? `: ${n}` : ''}.${minorsNote(res)}`)
      onDone()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">
          Google Таблиця
        </CardTitle>
        <CardDescription>Посилання на таблицю відповідей форми з доступом на перегляд.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Посилання" htmlFor="sheet-url">
            <Input id="sheet-url" type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://docs.google.com/spreadsheets/d/…" />
          </Field>
          <InlineError message={error} />
          {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
          <div>
            <Button type="submit" disabled={pending || !url.trim()}>
              {pending ? 'Імпортуємо…' : 'Імпортувати'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

/** Код фрагмента має вигляд «I01-002» або «F01-Q2»: перша частина — код респондента. */
function respondentOf(fragmentCode: string): string {
  const i = fragmentCode.indexOf('-')
  return i > 0 ? fragmentCode.slice(0, i) : ''
}

/** Скільки фрагментів показуємо одразу: сотні карток поспіль роблять сторінку неозорою. */
const FRAG_PAGE = 30

function FragmentsSection({ projectId, respondents, canEdit, onEdited }: { projectId: string; respondents: Loose[]; canEdit: boolean; onEdited: () => void }) {
  const [params, setParams] = useSearchParams()
  const fragParam = params.get('fragment') ?? ''
  const initialResp = fragParam ? respondentOf(fragParam) : ''
  const [q, setQ] = useState(fragParam && !initialResp ? fragParam : (params.get('q') ?? ''))
  const [applied, setApplied] = useState({ q: fragParam && !initialResp ? fragParam : (params.get('q') ?? ''), source_type: '', respondent: initialResp })
  const [source, setSource] = useState('__all__')
  const [respondent, setRespondent] = useState(initialResp || '__all__')
  const frags = useApi(() => api.fragments(projectId, applied), [projectId, applied.q, applied.source_type, applied.respondent])
  const items = list<Loose>(frags.data, 'fragments')
  const highlight = fragParam
  const [limit, setLimit] = useState(FRAG_PAGE)
  const hlIndex = highlight ? items.findIndex((f) => str(f, 'code', 'fragment_code', 'id') === highlight || str(f, 'id') === highlight) : -1
  const shown = items.slice(0, Math.max(limit, hlIndex + 1))

  useEffect(() => {
    if (!fragParam) return
    const r = respondentOf(fragParam)
    if (r) {
      setRespondent(r)
      setQ('')
      setApplied({ q: '', source_type: '', respondent: r })
    } else {
      setQ(fragParam)
      setApplied((a) => ({ ...a, q: fragParam }))
    }
  }, [fragParam])

  useEffect(() => {
    if (!highlight || !items.length) return
    // Чекаємо, поки домалюється таблиця респондентів над фрагментами, і тоді прокручуємо.
    const t = setTimeout(() => {
      const el = document.getElementById(`fragment-${highlight}`)
      if (el) {
        el.scrollIntoView({ block: 'center' })
        el.focus({ preventScroll: true })
      }
    }, 400)
    return () => clearTimeout(t)
  }, [highlight, items.length, respondents.length])

  function apply(src: string, who: string) {
    setLimit(FRAG_PAGE)
    setApplied({ q: q.trim(), source_type: src === '__all__' ? '' : src, respondent: who === '__all__' ? '' : who })
    if (params.has('fragment')) {
      params.delete('fragment')
      setParams(params, { replace: true })
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    apply(source, respondent)
  }

  const respOptions = [{ value: '__all__', label: 'Усі респонденти' }, ...respondents.map((r) => ({ value: str(r, 'code', 'id') ?? '', label: str(r, 'code', 'label', 'id') ?? '' })).filter((o) => o.value)]

  return (
    <Section title="Фрагменти" description="Знеособлені одиниці значення з метаданими. Повнотекстовий пошук і фільтри." id="frag-h">
      <form onSubmit={submit} className="mb-4 grid gap-3 md:grid-cols-[1fr_200px_200px_auto]" role="search" aria-label="Пошук фрагментів">
        <div className="relative">
          <Input aria-label="Пошуковий запит" className="" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Слово, фраза або код фрагмента" />
        </div>
        <Select value={source} onValueChange={(v) => { setSource(v); apply(v, respondent) }} options={SOURCE_OPTIONS} ariaLabel="Тип джерела" />
        <Select value={respondent} onValueChange={(v) => { setRespondent(v); apply(source, v) }} options={respOptions} ariaLabel="Респондент" />
        <Button type="submit" variant="secondary">
          Шукати
        </Button>
      </form>
      <DataState loading={frags.loading} error={frags.error} empty={items.length === 0} onRetry={frags.reload} emptyTitle="Фрагментів не знайдено" emptyHint="Зміни запит або завантаж дані.">
        <p className="mb-2 text-xs text-muted-foreground" aria-live="polite">
          Знайдено: {num(frags.data, 'total', 'count') ?? items.length}
        </p>
        <ul className="flex flex-col divide-y divide-border border-y border-border">
          {shown.map((f, i) => {
            const fid = str(f, 'code', 'fragment_code', 'id') ?? String(i)
            const isHl = highlight && (fid === highlight || str(f, 'id') === highlight)
            return (
              <li key={fid + i} id={`fragment-${fid}`} tabIndex={isHl ? -1 : undefined} className={`scroll-mt-24 p-4 ${isHl ? 'bg-accent-soft outline-2 outline-primary' : ''}`}>
                <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <span className="font-mono">[{fid}]</span>
                  {canEdit && (
                    <span className="order-last ml-auto">
                      <FragmentEdit
                        projectId={projectId}
                        f={f}
                        onSaved={() => {
                          frags.reload()
                          onEdited()
                        }}
                      />
                    </span>
                  )}
                  {str(f, 'respondent', 'respondent_code', 'respondent_id') && <span>респондент {str(f, 'respondent', 'respondent_code', 'respondent_id')}</span>}
                  {str(f, 'source_type', 'source') && <Badge variant="muted">{sourceTypeLabel(str(f, 'source_type', 'source'))}</Badge>}
                  {str(f, 'question_id') && <span>· питання {str(f, 'question_id')}</span>}
                  {str(f, 'speaker_label') && str(f, 'source_type') === 'transcript' && <span>· {str(f, 'speaker_label')}</span>}
                  {num(f, 'start') !== undefined && <span>· {fmtTime(num(f, 'start'))}–{fmtTime(num(f, 'end'))}</span>}
                  {pick(f, 'transcript_verified') === false && <Badge variant="outline">розшифровка не звірена</Badge>}
                  {str(f, 'segment') && <span>· сегмент {str(f, 'segment')}</span>}
                </div>
                {str(f, 'context') && <p className="mb-1 text-sm italic text-muted-foreground">Питання: {str(f, 'context')}</p>}
                <p className="leading-relaxed">{withLowConfidence(str(f, 'text', 'content', 'quote') ?? textOf(f), arr<unknown>(f, 'low_confidence'))}</p>
                {arr<unknown>(f, 'codes').length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {arr<unknown>(f, 'codes').map((c, j) => (
                      <Badge key={j} variant="accent">
                        {textOf(c)}
                      </Badge>
                    ))}
                  </div>
                )}
              </li>
            )
          })}
        </ul>
        {items.length > shown.length && (
          <Button variant="outline" className="mt-6" onClick={() => setLimit(shown.length + 50)}>
            Показати ще (лишилось {items.length - shown.length})
          </Button>
        )}
      </DataState>
    </Section>
  )
}
