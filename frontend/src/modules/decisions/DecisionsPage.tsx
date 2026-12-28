import { useState } from 'react'
import { ClipboardCheck } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { formatDate, list, pick, str, textOf, type Loose } from '@/lib/utils'
import { PageHeader } from '@/components/page'
import { DataState } from '@/components/states'
import { Badge } from '@/components/ui/badge'
import { choiceLabel, gateKind, GATE_META } from '../pipeline/model'

export function DecisionsPage() {
  const { id, canEdit } = useProject()
  const [outcomeFor, setOutcomeFor] = useState<Loose | null>(null)
  const [outcome, setOutcome] = useState('')
  const d = useApi(() => api.decisions(id), [id])
  const items = list<Loose>(d.data, 'decisions')
    .slice()
    .sort((a, b) => String(str(b, 'created_at', 'at') ?? '').localeCompare(String(str(a, 'created_at', 'at') ?? '')))

  return (
    <>
      <PageHeader
        title="Журнал рішень"
        description="Хто, коли, що вирішив і чому. Після другої хвилі або перших продажів рішення можна звірити з результатом."
        method={<p>Кожне рішення на точці зупинки конвеєра потрапляє сюди з обов’язковою причиною. Заперечення без нових даних висновку не змінює — незгода фіксується тут.</p>}
      />
      <DataState loading={d.loading} error={d.error} empty={items.length === 0} onRetry={d.reload} emptyTitle="Рішень ще немає" emptyHint="Рішення з’являються, коли конвеєр зупиняється на точці рішення людини.">
        <ol className="relative flex flex-col border-l border-border pl-6">
          {items.map((x, i) => {
            const gate = str(x, 'gate', 'stage') ?? ''
            const kind = gateKind(gate)
            const user = pick<unknown>(x, 'user', 'author', 'by', 'user_email', 'email')
            return (
              <li key={str(x, 'id') ?? i} className="relative pb-8">
                <span aria-hidden className="absolute -left-[31px] top-1.5 size-2.5 rounded-full border-2 border-background bg-primary" />
                <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                  <time dateTime={str(x, 'created_at', 'at')}>{formatDate(str(x, 'created_at', 'at'))}</time>
                  <span aria-hidden>·</span>
                  <span>{typeof user === 'object' ? (str(user, 'name', 'email') ?? '—') : textOf(user) || 'невідомо'}</span>
                </div>
                <p className="mt-1 font-medium">
                  {str(x, 'gate_title') ?? (kind ? GATE_META[kind].title : gate || 'Рішення')}: <Badge variant="accent">{choiceLabel(str(x, 'choice', 'decision'), gate)}</Badge>
                </p>
                <p className="mt-2 whitespace-pre-wrap text-sm">
                  <span className="font-medium">Причина: </span>
                  {str(x, 'reason', 'rationale', 'comment') ?? '—'}
                </p>
                {str(x, 'own_opinion') && (
                  <p className="mt-1 whitespace-pre-wrap text-sm text-muted-foreground">
                    <span className="font-medium text-foreground">Думка команди до розбору: </span>
                    {str(x, 'own_opinion')}
                  </p>
                )}
                {str(x, 'outcome', 'result', 'check_result') ? (
                  <p className="mt-2 rounded-md bg-muted/50 px-3 py-2 text-sm">
                    <span className="font-medium">Що показала пізніша перевірка: </span>
                    {str(x, 'outcome', 'result', 'check_result')}
                  </p>
                ) : (
                  canEdit && str(x, 'id') && (
                    <Button variant="ghost" size="sm" className="mt-1 px-0" onClick={() => setOutcomeFor(x)}>
                      <ClipboardCheck aria-hidden /> Записати результат перевірки
                    </Button>
                  )
                )}
              </li>
            )
          })}
        </ol>
      </DataState>
      {outcomeFor && (
        <ConfirmDialog
          title="Що показала перевірка"
          description="Наприклад, результат другої хвилі, тесту на лендингу чи перших продажів. Так команда бачить, які рішення справдилися."
          confirmLabel="Записати"
          onConfirm={async () => {
            if (outcome.trim().length < 3) throw new Error('Опишіть результат')
            await api.decisionOutcome(id, str(outcomeFor, 'id') ?? '', outcome.trim())
            setOutcome('')
            d.reload()
          }}
          onClose={() => setOutcomeFor(null)}
        >
          <Field label="Результат" htmlFor="dec-outcome">
            <Textarea id="dec-outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)} />
          </Field>
        </ConfirmDialog>
      )}
    </>
  )
}
