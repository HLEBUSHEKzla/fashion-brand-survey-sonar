import { useRef } from 'react'
import { Trash2 } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { BudgetNote } from '@/components/BudgetNote'
import { Select } from '@/components/ui/select'
import { useState, type FormEvent } from 'react'
import { Plus, ShieldQuestion } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { arr, formatDate, list, pick, str, textOf, type Loose, plural } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { EvidenceBadge } from '@/components/evidence'
import { FragmentLink, Quote } from '@/components/quote'

const CLAIM_STATUS: Record<string, { label: string; cls: string }> = {
  needs_source: { label: 'потрібне джерело', cls: 'bg-muted text-muted-foreground' },
  not_enough: { label: 'даних недостатньо', cls: 'bg-muted text-muted-foreground' },
  confirmed: { label: 'підтверджено', cls: 'bg-[var(--ev-behavior-bg)] text-[var(--ev-behavior-fg)]' },
  supported: { label: 'підтверджено', cls: 'bg-[var(--ev-behavior-bg)] text-[var(--ev-behavior-fg)]' },
  contradicted: { label: 'суперечить даним', cls: 'border-destructive bg-transparent text-destructive' },
  contradicts: { label: 'суперечить даним', cls: 'border-destructive bg-transparent text-destructive' },
  unverified: { label: 'не перевірено', cls: 'bg-muted text-muted-foreground' },
  unchecked: { label: 'не перевірено', cls: 'bg-muted text-muted-foreground' },
  not_enough_data: { label: 'не перевірено (бракує даних)', cls: 'bg-muted text-muted-foreground' },
  outdated: { label: 'застаріло', cls: 'bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)]' },
  stale: { label: 'застаріло', cls: 'bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)]' },
}

function ClaimStatus({ s }: { s?: string }) {
  const k = (s ?? 'unverified').toLowerCase()
  const meta = CLAIM_STATUS[k] ?? { label: s ?? 'не перевірено', cls: 'bg-muted text-muted-foreground' }
  return <Badge className={`border-transparent ${meta.cls}`}>{meta.label}</Badge>
}

export function KnowledgePage() {
  const { id, canEdit } = useProject()
  const docs = useApi(() => api.knowledge(id), [id])
  const items = list<Loose>(docs.data, 'documents', 'docs')
  const [checks, setChecks] = useState<Record<string, Loose>>({})
  const [busy, setBusy] = useState<string>()
  const [err, setErr] = useState<string>()
  const [deleting, setDeleting] = useState<Loose | null>(null)

  async function check(docId: string) {
    setBusy(docId)
    setErr(undefined)
    try {
      const r = await api.checkKnowledge(id, docId)
      setChecks((c) => ({ ...c, [docId]: r }))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  return (
    <>
      <PageHeader
        label="База знань"
        title="що ти вже *знаєш*"
        description="Усе, що команда вже знає: брендбук, попередні дослідження, нотатки. Сонар використовує ці матеріали, але не приймає їх на віру."
        method={
          <>
            <p>З документа виділяються окремі твердження з цитатою. Кожне зіставляється з даними респондентів і отримує статус: підтверджено, суперечить даним, не перевірено або застаріло.</p>
            <p>Твердження з бази саме по собі має рівень «гіпотеза», навіть якщо його написав засновник. Суперечність не вирішується автоматично — вона стає окремим сигналом.</p>
          </>
        }
      />
      {canEdit && <AddDoc projectId={id} onAdded={docs.reload} />}
      <InlineError message={err} />
      <Section title="Документи" id="kb-docs-h">
        <DataState loading={docs.loading} error={docs.error} empty={items.length === 0} onRetry={docs.reload} emptyTitle="База знань порожня" emptyHint="Додай документ вище або завантаж демо-набір.">
          <div className="flex flex-col gap-4">
            {items.map((d, i) => {
              const did = str(d, 'id') ?? String(i)
              const res = checks[did]
              const claims = arr<Loose>(res ?? d, 'claims', 'statements')
              return (
                <Card key={did}>
                  <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <CardTitle as="h3">{str(d, 'title', 'name') ?? `Документ ${i + 1}`}</CardTitle>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {[
                            KIND_LABEL[str(d, 'kind') ?? ''] ?? str(d, 'kind', 'type', 'doc_type'),
                            str(d, 'author'),
                            str(d, 'created_at', 'date') && formatDate(str(d, 'created_at', 'date')),
                            str(d, 'version') && `версія ${str(d, 'version')}`,
                            str(d, 'checked_at') && `перевірено ${formatDate(str(d, 'checked_at'))}`,
                            arr(d, 'claims').length && `${arr(d, 'claims').length} ${plural(arr(d, 'claims').length, 'твердження', 'твердження', 'тверджень')}`,
                          ]
                            .filter(Boolean)
                            .join(' · ')}
                        </p>
                      </div>
                      {canEdit && (
                        <div className="flex items-start gap-1">
                          <span className="flex flex-col items-end">
                            <Button variant="outline" size="sm" onClick={() => check(did)} disabled={busy === did}>
                              <ShieldQuestion aria-hidden /> {busy === did ? 'Перевіряємо…' : 'Перевірити твердження'}
                            </Button>
                            <BudgetNote className="mt-0.5" />
                          </span>
                          <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-destructive" onClick={() => setDeleting(d)} aria-label={`Видалити документ ${str(d, 'title')}`}>
                            <Trash2 aria-hidden />
                          </Button>
                        </div>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="flex flex-col gap-3">
                    {str(d, 'text', 'content', 'summary') && <p className="line-clamp-4 whitespace-pre-wrap text-sm text-muted-foreground">{str(d, 'text', 'content', 'summary')}</p>}
                    {claims.length > 0 && (
                      <ul className="flex flex-col divide-y divide-border rounded-md border border-border">
                        {claims.map((c, j) => (
                          <li key={j} className="flex flex-col gap-2 p-3">
                            <div className="flex flex-wrap items-center gap-2">
                              <ClaimStatus s={str(c, 'status', 'verdict', 'state')} />
                              <EvidenceBadge level={pick(c, 'evidence_level', 'level') ?? 'hypothesis'} />
                            </div>
                            <p className="text-sm">{str(c, 'text', 'claim', 'statement') ?? textOf(c)}</p>
                            {str(c, 'explanation', 'reason', 'note') && <p className="text-xs text-muted-foreground">{str(c, 'explanation', 'reason', 'note')}</p>}
                            {arr<unknown>(c, 'fragment_ids').length > 0 && (
                              <p className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                                Фрагменти:{' '}
                                {arr<unknown>(c, 'fragment_ids').map((f) => (
                                  <FragmentLink key={textOf(f)} id={textOf(f)} />
                                ))}
                              </p>
                            )}
                            {arr(c, 'evidence', 'quotes_for', 'supporting').slice(0, 2).map((q, k) => (
                              <Quote key={`f${k}`} q={q} tone="for" />
                            ))}
                            {arr(c, 'counter_evidence', 'quotes_against', 'contradicting').slice(0, 2).map((q, k) => (
                              <Quote key={`a${k}`} q={q} tone="against" />
                            ))}
                          </li>
                        ))}
                      </ul>
                    )}
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </DataState>
      </Section>
      {deleting && (
        <ConfirmDialog
          title={`Видалити «${str(deleting, 'title')}»?`}
          description="Документ і перевірені твердження з нього зникнуть з бази знань."
          confirmLabel="Видалити"
          destructive
          onConfirm={async () => {
            await api.deleteKnowledge(id, str(deleting, 'id') ?? '')
            docs.reload()
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}

const KIND_LABEL: Record<string, string> = { internal: 'внутрішній документ', external: 'зовнішнє дослідження', expert: 'думка експерта', sales: 'дані продажів' }
const KIND_OPTIONS = Object.entries(KIND_LABEL).map(([value, label]) => ({ value, label }))

function AddDoc({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const [title, setTitle] = useState('')
  const [text, setText] = useState('')
  const [kind, setKind] = useState('internal')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const [fileMsg, setFileMsg] = useState<string>()
  async function upload() {
    const f = fileRef.current?.files?.[0]
    if (!f) return setError('Обери файл')
    setPending(true)
    setError(undefined)
    setFileMsg(undefined)
    try {
      await api.uploadKnowledge(projectId, f, kind)
      setFileMsg(`Файл «${f.name}» додано.`)
      if (fileRef.current) fileRef.current.value = ''
      onAdded()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      await api.addKnowledge(projectId, title.trim(), text.trim(), kind)
      setTitle('')
      setText('')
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
          <Plus className="size-4" aria-hidden /> Додати документ
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="mb-5 flex flex-col gap-3 border-b border-border pb-5">
          <Field label="Тип джерела" htmlFor="kb-kind" hint="Від типу залежить, як твердження зважуються проти даних респондентів.">
            <Select id="kb-kind" value={kind} onValueChange={setKind} options={KIND_OPTIONS} />
          </Field>
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Файл (pdf, docx, md, txt, csv, xlsx)" htmlFor="kb-file">
              <Input id="kb-file" ref={fileRef} type="file" accept=".pdf,.docx,.md,.txt,.csv,.xlsx" />
            </Field>
            <Button type="button" variant="outline" onClick={upload} disabled={pending}>
              Завантажити файл
            </Button>
          </div>
          {fileMsg && <p role="status" className="text-sm text-primary">{fileMsg}</p>}
        </div>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <p className="text-sm text-muted-foreground">Або встав текст:</p>
          <Field label="Назва" htmlFor="kb-title">
            <Input id="kb-title" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="Напр., Нотатки з розмови з виробником" />
          </Field>
          <Field label="Текст" htmlFor="kb-text">
            <Textarea id="kb-text" value={text} onChange={(e) => setText(e.target.value)} required className="min-h-[140px]" />
          </Field>
          <InlineError message={error} />
          <div>
            <Button type="submit" disabled={pending || !title.trim() || !text.trim()}>
              {pending ? 'Додаємо…' : 'Додати'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
