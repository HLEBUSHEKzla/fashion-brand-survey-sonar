import { useState } from 'react'
import { Check, History, Pencil, RotateCcw, X } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { arr, formatDate, list, pick, str, textOf, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { DataState, EmptyState, InlineError } from '@/components/states'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'

export const FINDING_STATUS: Record<string, { label: string; cls: string }> = {
  open: { label: 'відкрита', cls: 'bg-muted text-muted-foreground' },
  accepted: { label: 'прийнято', cls: 'bg-[var(--ev-behavior-bg)] text-[var(--ev-behavior-fg)]' },
  rejected: { label: 'відхилено', cls: 'bg-muted text-muted-foreground line-through' },
}

/** Дії над знахідкою аудиту: прийняти (за потреби — з новим текстом питання), відхилити з причиною. */
export function FindingActions({ projectId, finding, questionText, onDone }: { projectId: string; finding: Loose; questionText?: string; onDone: (msg: string) => void }) {
  const fid = str(finding, 'id') ?? ''
  const status = str(finding, 'status') ?? 'open'
  const [mode, setMode] = useState<null | 'accept' | 'reject' | 'replace'>(null)
  const [newText, setNewText] = useState('')
  if (!fid) return null
  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
      <Badge variant="outline" className={FINDING_STATUS[status]?.cls}>
        {FINDING_STATUS[status]?.label ?? status}
      </Badge>
      {str(finding, 'resolution') && <span className="text-xs text-muted-foreground">{str(finding, 'resolution')}</span>}
      <div className="ml-auto flex flex-wrap gap-1">
        {status !== 'accepted' && (
          <Button size="sm" variant="outline" onClick={() => setMode('accept')}>
            <Check aria-hidden /> Прийняти
          </Button>
        )}
        {questionText !== undefined && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setNewText(str(finding, 'suggestion') && /[?？]$/.test(str(finding, 'suggestion') ?? '') ? (str(finding, 'suggestion') ?? '') : questionText)
              setMode('replace')
            }}
          >
            <Pencil aria-hidden /> Замінити текст питання
          </Button>
        )}
        {status !== 'rejected' && (
          <Button size="sm" variant="ghost" onClick={() => setMode('reject')}>
            <X aria-hidden /> Відхилити
          </Button>
        )}
      </div>
      {mode === 'accept' && (
        <ConfirmDialog
          title="Прийняти знахідку?"
          description="Знахідку буде позначено прийнятою. Текст питання не зміниться — для цього є «Замінити текст питання»."
          confirmLabel="Прийняти"
          askReason="Коментар (що зробимо)"
          onConfirm={async (reason) => {
            await api.patchFinding(projectId, fid, { status: 'accepted', reason })
            onDone('Знахідку прийнято.')
          }}
          onClose={() => setMode(null)}
        />
      )}
      {mode === 'reject' && (
        <ConfirmDialog
          title="Відхилити знахідку?"
          description="Аудит може помилятися. Запишіть, чому питання лишається як є — це піде в журнал."
          confirmLabel="Відхилити"
          askReason="Причина"
          onConfirm={async (reason) => {
            await api.patchFinding(projectId, fid, { status: 'rejected', reason })
            onDone('Знахідку відхилено.')
          }}
          onClose={() => setMode(null)}
        />
      )}
      {mode === 'replace' && (
        <ConfirmDialog
          title={`Новий текст питання ${str(finding, 'question_id') ?? ''}`}
          description="Збережеться нова версія плану; попередню можна відновити на вкладці «Версії»."
          confirmLabel="Замінити і прийняти"
          onConfirm={async () => {
            if (newText.trim().length < 5) throw new Error('Текст питання надто короткий')
            await api.patchFinding(projectId, fid, { status: 'accepted', new_text: newText.trim(), reason: 'Текст питання замінено' })
            onDone('Текст питання замінено, створено нову версію плану.')
          }}
          onClose={() => setMode(null)}
        >
          {questionText && <p className="text-sm italic text-muted-foreground">Було: «{questionText}»</p>}
          <Field label="Новий текст" htmlFor={`nt-${fid}`}>
            <Textarea id={`nt-${fid}`} value={newText} onChange={(e) => setNewText(e.target.value)} />
          </Field>
        </ConfirmDialog>
      )}
    </div>
  )
}

/** Матриця покриття «ціль → питання» і питання без цілей. */
export function CoverageMatrix({ audit, questions }: { audit: unknown; questions: { id: string; text: string; goals: string[] }[] }) {
  const coverage = list<Loose>(audit, 'coverage')
  const orphans = arr<unknown>(audit, 'orphan_questions').map(textOf)
  // Запасний варіант, поки бекенд не віддає coverage: будуємо з goal_ids питань.
  const rows = coverage.length
    ? coverage.map((c) => ({ goal: str(c, 'goal_id') ?? '', text: str(c, 'text') ?? '', qs: arr<unknown>(c, 'questions').map(textOf) }))
    : Array.from(new Set(questions.flatMap((q) => q.goals))).map((g) => ({ goal: g, text: '', qs: questions.filter((q) => q.goals.includes(g)).map((q) => q.id) }))
  const orph = coverage.length ? orphans : questions.filter((q) => q.goals.length === 0).map((q) => q.id)
  if (!rows.length) return <EmptyState title="Покриття ще не пораховано" hint="Додайте цілі й прив’яжіть до них питання на вкладці «План»." />
  return (
    <Section title="Матриця покриття цілей" description="Скільки питань працює на кожну ціль. Ціль без питань — дані по ній не з’являться; одне питання на ціль — крихко." id="coverage-h">
      <Table caption="Покриття цілей питаннями">
        <THead>
          <TR>
            <TH>Ціль</TH>
            <TH>Питання</TH>
            <TH className="text-right">Кількість</TH>
          </TR>
        </THead>
        <TBody>
          {rows.map((r) => (
            <TR key={r.goal}>
              <TD>
                <span className="font-mono text-xs">{r.goal}</span>
                {r.text && <span className="block text-sm">{r.text}</span>}
              </TD>
              <TD className="font-mono text-xs">{r.qs.join(', ') || <span className="font-sans text-destructive">немає жодного питання</span>}</TD>
              <TD className="text-right tabular-nums">
                <Badge variant="outline" className={r.qs.length === 0 ? 'text-destructive' : r.qs.length === 1 ? 'text-[var(--ev-signal-fg)]' : ''}>
                  {r.qs.length}
                </Badge>
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
      <p className="mt-3 text-sm">
        <span className="font-medium">Питання без цілі: </span>
        {orph.length ? <span className="font-mono text-xs">{orph.join(', ')}</span> : <span className="text-muted-foreground">немає</span>}
      </p>
    </Section>
  )
}

/** Версії плану з переглядом і відновленням. */
export function PlanVersions({ projectId, canEdit, onRestored }: { projectId: string; canEdit: boolean; onRestored: (msg: string) => void }) {
  const v = useApi(() => api.planVersions(projectId), [projectId])
  const items = list<Loose>(v.data, 'versions')
  const [open, setOpen] = useState<string>()
  const [restoring, setRestoring] = useState<string>()
  const [err, setErr] = useState<string>()
  return (
    <Section title="Версії плану" description="Кожне збереження і кожна заміна тексту питання створює версію. Відновлення теж зберігається як нова версія." id="versions-h">
      <InlineError message={err} />
      <DataState loading={v.loading} error={v.error} empty={items.length === 0} onRetry={v.reload} emptyTitle="Версій ще немає" emptyHint="Перша версія з’явиться після збереження плану.">
        <ul className="flex flex-col gap-2">
          {items
            .slice()
            .sort((a, b) => Number(str(b, 'version')) - Number(str(a, 'version')))
            .map((x, i) => {
              const ver = str(x, 'version') ?? String(i)
              const qs = list<Loose>(x, 'questions')
              const qCount = typeof pick(x, 'questions') === 'number' ? (pick(x, 'questions') as number) : qs.length
              return (
                <li key={ver} className="rounded-lg border border-border p-3">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <History className="size-4 text-muted-foreground" aria-hidden />
                    <span className="font-medium">Версія {ver}</span>
                    {i === 0 && <Badge variant="accent">поточна</Badge>}
                    <span className="text-muted-foreground">{[str(x, 'author'), formatDate(str(x, 'created_at'))].filter(Boolean).join(' · ')}</span>
                    {str(x, 'note') && <span className="text-muted-foreground">— {str(x, 'note')}</span>}
                    {qCount > 0 && <span className="text-muted-foreground">· {qCount} питань</span>}
                    <div className="ml-auto flex gap-1">
                      {qs.length > 0 && (
                        <Button size="sm" variant="ghost" aria-expanded={open === ver} onClick={() => setOpen(open === ver ? undefined : ver)}>
                          {open === ver ? 'Сховати' : `Питання (${qs.length})`}
                        </Button>
                      )}
                      {canEdit && i > 0 && (
                        <Button size="sm" variant="outline" onClick={() => setRestoring(ver)}>
                          <RotateCcw aria-hidden /> Відновити
                        </Button>
                      )}
                    </div>
                  </div>
                  {open === ver && (
                    <ol className="mt-2 list-decimal space-y-1 pl-6 text-sm">
                      {qs.map((q, j) => (
                        <li key={j}>
                          <span className="font-mono text-xs text-muted-foreground">{str(q, 'id')}</span> {str(q, 'text') ?? textOf(q)}
                        </li>
                      ))}
                    </ol>
                  )}
                </li>
              )
            })}
        </ul>
      </DataState>
      {restoring && (
        <ConfirmDialog
          title={`Відновити версію ${restoring}?`}
          description="Поточний план збережеться в історії, відновлена версія стане новою поточною. Після цього варто повторити аудит."
          confirmLabel="Відновити"
          onConfirm={async () => {
            setErr(undefined)
            await api.restorePlanVersion(projectId, restoring)
            await v.reload()
            onRestored(`Версію ${restoring} відновлено.`)
          }}
          onClose={() => setRestoring(undefined)}
        />
      )}
    </Section>
  )
}
