import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, ClipboardPaste, Pencil } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { sourceTypeLabel } from '@/components/quote'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

/** Вставити текст інтерв’ю вручну: відправляється у /files як .txt. */
export function PasteInterviewCard({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const [name, setName] = useState('')
  const [kind, setKind] = useState('interview')
  const [text, setText] = useState('')
  const [service, setService] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const [msg, setMsg] = useState<string>()
  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      const safe = (name.trim() || `interview-${new Date().toISOString().slice(0, 10)}`).replace(/[^\p{L}\p{N}_-]+/gu, '_')
      const prefix = kind === 'transcript' ? 'transcript_' : 'interview_'
      const file = new File([text], `${prefix}${safe}.txt`, { type: 'text/plain' })
      const res = await api.uploadFile(projectId, file, kind === 'transcript' && service.trim() ? { service: service.trim() } : undefined)
      setMsg(str(res, 'message', 'detail') ?? 'Текст додано. Він буде знеособлений і розбитий на фрагменти.')
      setText('')
      setName('')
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
        <CardTitle as="h2" className="flex items-center gap-2 text-base">
          <ClipboardPaste className="size-4" aria-hidden /> Вставити текст інтерв’ю
        </CardTitle>
        <CardDescription>
          Для письмових інтерв’ю або розшифровки, скопійованої зі стороннього сервісу. Формат реплік: «Інтерв’юер: …» / «Респондент: …» або «Speaker 1: …». Імена й контакти буде знеособлено.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Назва (без імені людини)" htmlFor="pi-name">
              <Input id="pi-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Напр., інтерв’ю 09" />
            </Field>
            <Field label="Тип" htmlFor="pi-kind">
              <Select
                id="pi-kind"
                value={kind}
                onValueChange={setKind}
                options={[
                  { value: 'interview', label: 'Письмове інтерв’ю' },
                  { value: 'transcript', label: 'Розшифровка аудіо' },
                ]}
              />
            </Field>
          </div>
          {kind === 'transcript' && (
            <Field label="Сервіс розшифровки" htmlFor="pi-svc" hint="Для довідки, напр. «Whisper», «Otter».">
              <Input id="pi-svc" value={service} onChange={(e) => setService(e.target.value)} />
            </Field>
          )}
          <Field label="Текст" htmlFor="pi-text">
            <Textarea id="pi-text" value={text} onChange={(e) => setText(e.target.value)} className="min-h-[180px]" required />
          </Field>
          <InlineError message={error} />
          {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
          <div>
            <Button type="submit" disabled={pending || text.trim().length < 20}>
              {pending ? 'Додаємо…' : 'Додати текст'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

const ROLE_OPTIONS = [
  { value: 'respondent', label: 'Респондент' },
  { value: 'interviewer', label: 'Інтерв’юер' },
  { value: 'other', label: 'Інша людина' },
]

/** Кнопка і діалог правки фрагмента: дознеособити текст або змінити роль мовця. */
export function FragmentEdit({ projectId, f, onSaved }: { projectId: string; f: Loose; onSaved: () => void }) {
  const fid = str(f, 'code', 'fragment_code', 'id') ?? ''
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(str(f, 'text', 'content') ?? '')
  const [role, setRole] = useState(str(f, 'speaker_role') ?? '')
  const isTranscript = str(f, 'source_type') === 'transcript'
  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)} aria-label={`Виправити фрагмент ${fid}`}>
        <Pencil aria-hidden /> Виправити
      </Button>
      {open && (
        <ConfirmDialog
          title={`Фрагмент ${fid}`}
          description="Замініть ім’я, телефон, адресу чи інші дані, що вказують на людину, на [ім’я], [телефон] тощо. Зміст відповіді не переписуйте — цитата має лишатися дослівною."
          confirmLabel="Зберегти"
          onConfirm={async () => {
            await api.patchFragment(projectId, typeof f.id === 'number' ? (f.id as number) : fid, { text: text.trim(), speaker_role: isTranscript && role ? role : undefined })
            onSaved()
          }}
          onClose={() => setOpen(false)}
        >
          <Field label="Текст фрагмента" htmlFor={`fe-${fid}`}>
            <Textarea id={`fe-${fid}`} value={text} onChange={(e) => setText(e.target.value)} className="min-h-[140px]" />
          </Field>
          {isTranscript && (
            <Field label="Хто говорить" htmlFor={`fr-${fid}`}>
              <Select id={`fr-${fid}`} value={role} onValueChange={setRole} options={ROLE_OPTIONS} />
            </Field>
          )}
        </ConfirmDialog>
      )}
    </>
  )
}

const FLAG_LABEL: Record<string, string> = {
  duplicate: 'можливий дублікат',
  short: 'надто короткі відповіді',
  straightlining: 'однакові відповіді підряд',
  inconsistent: 'суперечливі відповіді',
}

/** Якість відповідей і вибірки: підозрілі анкети й попередження про склад вибірки. */
export function DataQuality({ projectId, refreshKey }: { projectId: string; refreshKey?: unknown }) {
  const q = useApi(() => api.dataQuality(projectId), [projectId, refreshKey])
  const flagged = list<Loose>(q.data, 'respondents').filter((r) => list(r, 'flags').length > 0)
  const sample = pick<Loose>(q.data, 'sample') ?? {}
  const warnings = list<unknown>(sample, 'warnings').map(textOf)
  const bySource = pick<Loose>(sample, 'by_source') ?? {}
  return (
    <Section
      title="Якість відповідей і вибірки"
      description="Автоматичні позначки — привід переглянути відповідь, а не підстава її видалити. Рішення за людиною."
      id="quality-h"
    >
      <DataState loading={q.loading} error={q.error} empty={!q.data} onRetry={q.reload} emptyTitle="Перевірки якості ще немає" emptyHint="Вона з’являється після завантаження даних.">
        <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          <Card>
            <CardContent className="flex flex-col gap-2 p-4 text-sm">
              <p className="text-2xl font-semibold tabular-nums">{num(sample, 'n') ?? '—'}</p>
              <p className="text-muted-foreground">респондентів у вибірці</p>
              <ul className="text-xs text-muted-foreground">
                {Object.entries(bySource).map(([k, v]) => (
                  <li key={k}>
                    {sourceTypeLabel(k)}: {String(v)}
                  </li>
                ))}
              </ul>
              {warnings.length > 0 && (
                <ul className="mt-2 flex flex-col gap-1.5">
                  {warnings.map((w, i) => (
                    <li key={i} className="flex gap-2 text-sm">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[var(--ev-signal-fg)]" aria-hidden />
                      {w}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
          <div>
            {flagged.length === 0 ? (
              <p className="text-sm text-muted-foreground">Підозрілих відповідей не знайдено.</p>
            ) : (
              <ul className="flex flex-col divide-y divide-border rounded-lg border border-border">
                {flagged.map((r) => (
                  <li key={str(r, 'code')} className="flex flex-wrap items-start gap-2 p-3 text-sm">
                    <Link to={`?fragment=${encodeURIComponent(`${str(r, 'code')}-001`)}`} className="w-14 font-mono text-xs text-primary hover:underline" aria-label={`Відкрити відповіді ${str(r, 'code')}`}>
                      {str(r, 'code')}
                    </Link>
                    <div className="flex flex-1 flex-col gap-1">
                      {list<Loose>(r, 'flags').map((fl, j) => (
                        <p key={j}>
                          <Badge variant="outline" className="mr-2">
                            {FLAG_LABEL[str(fl, 'kind') ?? ''] ?? str(fl, 'kind')}
                          </Badge>
                          {str(fl, 'note')}
                          {str(fl, 'duplicate_of') && <span className="text-muted-foreground"> (схоже на {str(fl, 'duplicate_of')})</span>}
                        </p>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </DataState>
    </Section>
  )
}
