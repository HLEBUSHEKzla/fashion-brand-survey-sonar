import { useState, type FormEvent } from 'react'
import { Pencil, Plus, Scale, Trash2 } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { BudgetNote } from '@/components/BudgetNote'
import { Select } from '@/components/ui/select'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { formatDate, list, pick, str, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { EvidenceBadge } from '@/components/evidence'
import { AutoView } from '@/components/AutoView'

export function IdeasPage() {
  const { id, canEdit } = useProject()
  const ideas = useApi(() => api.ideas(id), [id])
  const items = list<Loose>(ideas.data, 'ideas')
  const [assess, setAssess] = useState<Record<string, Loose>>({})
  const [busy, setBusy] = useState<string>()
  const [err, setErr] = useState<string>()
  const [editing, setEditing] = useState<Loose | null>(null)
  const [deleting, setDeleting] = useState<Loose | null>(null)

  async function run(iid: string) {
    setBusy(iid)
    setErr(undefined)
    try {
      const r = await api.assessIdea(id, iid)
      setAssess((a) => ({ ...a, [iid]: r }))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  return (
    <>
      <PageHeader
        title="Банк ідей"
        description="Нові пропозиції команди, оцінені на основі сигналів дослідження. Оцінка — діапазон з доказами, а не вердикт."
        method={
          <>
            <p>Зовнішній погляд (Kahneman і Lovallo): для ідеї підбирається клас подібних рішень, і ідея розміщується в розподілі їхніх результатів з поправками, кожна з яких має доказ.</p>
            <p>Premortem (Klein): причини, чому ідея провалилася через рік, пишуть окремо модель і команда, потім списки об’єднуються.</p>
          </>
        }
      />
      {canEdit && <AddIdea projectId={id} onAdded={ideas.reload} />}
      <InlineError message={err} />
      <Section title="Ідеї" id="ideas-h">
        <DataState loading={ideas.loading} error={ideas.error} empty={items.length === 0} onRetry={ideas.reload} emptyTitle="Ідей ще немає" emptyHint="Додайте першу ідею вище.">
          <div className="flex flex-col gap-4">
            {items.map((it, i) => {
              const iid = str(it, 'id') ?? String(i)
              const stored = pick<Loose>(it, 'assessment', 'evaluation')
              const a = assess[iid] ?? (stored && typeof stored === 'object' && Object.keys(stored).length > 0 ? stored : undefined)
              return (
                <Card key={iid}>
                  <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <CardTitle as="h3">{str(it, 'title', 'name')}</CardTitle>
                        <p className="mt-1 text-xs text-muted-foreground">{[str(it, 'author'), str(it, 'created_at') && formatDate(str(it, 'created_at'))].filter(Boolean).join(' · ')}</p>
                        <Badge variant="muted" className="mt-1">{IDEA_STATUS[str(it, 'status') ?? 'new'] ?? str(it, 'status')}</Badge>
                      </div>
                      {canEdit && (
                        <div className="flex flex-wrap items-start gap-1">
                          <span className="flex flex-col items-end">
                            <Button variant="outline" size="sm" onClick={() => run(iid)} disabled={busy === iid}>
                              <Scale aria-hidden /> {busy === iid ? 'Оцінюємо…' : a ? 'Оцінити повторно' : 'Оцінити'}
                            </Button>
                            <BudgetNote className="mt-0.5" />
                          </span>
                          <Button variant="ghost" size="sm" onClick={() => setEditing(it)}>
                            <Pencil aria-hidden /> Правка і статус
                          </Button>
                          <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-destructive" onClick={() => setDeleting(it)} aria-label={`Видалити ідею ${str(it, 'title')}`}>
                            <Trash2 aria-hidden />
                          </Button>
                        </div>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="flex flex-col gap-3">
                    {str(it, 'description') && <p className="text-sm text-muted-foreground">{str(it, 'description')}</p>}
                    {(str(it, 'test_threshold') || str(it, 'test_result')) && (
                      <dl className="grid gap-1 text-sm">
                        {str(it, 'test_threshold') && (
                          <div>
                            <dt className="inline font-medium">Поріг успіху тесту: </dt>
                            <dd className="inline text-muted-foreground">{str(it, 'test_threshold')}</dd>
                          </div>
                        )}
                        {str(it, 'test_result') && (
                          <div>
                            <dt className="inline font-medium">Результат тесту: </dt>
                            <dd className="inline text-muted-foreground">{str(it, 'test_result')}</dd>
                          </div>
                        )}
                      </dl>
                    )}
                    {!a && <p className="text-xs text-muted-foreground">Ще не оцінено.</p>}
                    {a && (
                      <div className="rounded-md border border-border bg-muted/30 p-4">
                        {pick(a, 'evidence_level', 'level') !== undefined && <EvidenceBadge level={pick(a, 'evidence_level', 'level')} className="mb-3" />}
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
      {editing && <EditIdea projectId={id} it={editing} onClose={() => setEditing(null)} onSaved={ideas.reload} />}
      {deleting && (
        <ConfirmDialog
          title={`Видалити ідею «${str(deleting, 'title')}»?`}
          description="Ідея та її оцінка зникнуть з банку."
          confirmLabel="Видалити"
          destructive
          onConfirm={async () => {
            await api.deleteIdea(id, str(deleting, 'id') ?? '')
            ideas.reload()
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}

const IDEA_STATUS: Record<string, string> = { new: 'нова', testing: 'тестується', confirmed: 'підтверджена тестом', rejected: 'відхилена' }

function EditIdea({ projectId, it, onClose, onSaved }: { projectId: string; it: Loose; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(str(it, 'title') ?? '')
  const [description, setDescription] = useState(str(it, 'description') ?? '')
  const [status, setStatus] = useState(str(it, 'status') ?? 'new')
  const [threshold, setThreshold] = useState(str(it, 'test_threshold') ?? '')
  const [result, setResult] = useState(str(it, 'test_result') ?? '')
  return (
    <ConfirmDialog
      title="Ідея: правка і статус тесту"
      description="Поріг успіху запишіть до запуску тесту, результат — після. Так видно, чи тест справді щось перевірив."
      confirmLabel="Зберегти"
      onConfirm={async () => {
        await api.patchIdea(projectId, str(it, 'id') ?? '', { title: title.trim(), description: description.trim(), status, test_threshold: threshold.trim(), test_result: result.trim() })
        onSaved()
      }}
      onClose={onClose}
    >
      <Field label="Назва" htmlFor="ei-t">
        <Input id="ei-t" value={title} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field label="Опис" htmlFor="ei-d">
        <Textarea id="ei-d" value={description} onChange={(e) => setDescription(e.target.value)} />
      </Field>
      <Field label="Статус" htmlFor="ei-s">
        <Select id="ei-s" value={status} onValueChange={setStatus} options={Object.entries(IDEA_STATUS).map(([value, label]) => ({ value, label }))} />
      </Field>
      <Field label="Поріг успіху тесту" htmlFor="ei-th" hint="Напр.: «≥ 3% передзамовлень з 500 переходів».">
        <Input id="ei-th" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
      </Field>
      <Field label="Результат тесту" htmlFor="ei-r">
        <Textarea id="ei-r" value={result} onChange={(e) => setResult(e.target.value)} className="min-h-[60px]" />
      </Field>
    </ConfirmDialog>
  )
}

function AddIdea({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      await api.addIdea(projectId, title.trim(), description.trim())
      setTitle('')
      setDescription('')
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
        <CardTitle as="h2" className="flex items-center gap-2">
          <Plus className="size-4" aria-hidden /> Нова ідея
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Назва" htmlFor="idea-title">
            <Input id="idea-title" value={title} onChange={(e) => setTitle(e.target.value)} required />
          </Field>
          <Field label="Опис" htmlFor="idea-desc">
            <Textarea id="idea-desc" value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <InlineError message={error} />
          <div>
            <Button type="submit" disabled={pending || !title.trim()}>
              {pending ? 'Додаємо…' : 'Додати ідею'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
