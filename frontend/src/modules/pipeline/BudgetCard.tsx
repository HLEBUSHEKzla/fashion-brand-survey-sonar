import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { formatUsd } from '@/lib/utils'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { ErrorState, Spinner } from '@/components/states'

const TASK_LABELS: Record<string, string> = {
  'analysis.themes': 'Теми',
  'coding.code': 'Кодування фрагментів',
  'coding.codebook': 'Чернетка кодбука',
  'coding.reliability': 'Надійність кодування',
  'coding.merge': 'Нові думки, зведені в коди',
  'coding.collect': 'Пошук за новими кодами',
  'coding.selfcheck': 'Самоперевірка спірних кодів',
  'analysis.insights': 'Глибинний шар',
  'prioritization.disconfirm': 'Пошук спростувань',
  'prioritization.formalize': 'Критерії гіпотез у формули',
  'prioritization.confirm': 'Перевірка спростувань',
  'prioritization.enrich': 'Вага сигналів і відповідність ДНК',
  'strategy.skeptic_questions': 'Питання скептика',
  'strategy.skeptic_answers': 'Відповіді скептику за даними',
  'search.verify': 'Перевірка відповіді чату',
  'research.web': 'Пошук в інтернеті',
  'competitors.profile': 'Аналіз конкурентів',
  'quant.pilot': 'Пілот на синтетичних персонах',
  'knowledge.check': 'Перевірка бази знань',
  'prioritization.hypotheses': 'Гіпотези проти даних',
  'quant.questionnaire': 'Анкета другої хвилі',
  'search.chat': 'Чат',
  'search.research': 'Пошук в інтернеті',
  'strategy.alternatives': 'Альтернативи',
  'strategy.counterarguments': 'Контраргументи',
  'strategy.skeptic': 'Скептик',
  'survey_plan.audit': 'Аудит плану',
  'ideas.assess': 'Оцінка ідей',
  'competitors.analyze': 'Аналіз конкурентів',
  audit: 'Аудит плану',
  coding: 'Кодування',
  codebook: 'Кодбук',
  themes: 'Теми',
  signals: 'Сигнали',
  skeptic: 'Скептик',
  alternatives: 'Альтернативи',
  wave2: 'Друга хвиля',
  chat: 'Чат',
  knowledge: 'База знань',
  ideas: 'Ідеї',
  competitors: 'Конкуренти',
  research: 'Інтернет',
}

type TaskCost = { task: string; calls?: number; cost_usd?: number }

/** Виклики стенду порівняння й перевірок зводяться в один рядок, порожні не показуються. */
function byTask(rows: TaskCost[]): TaskCost[] {
  const service = rows.filter((r) => /^(bench|smoke)\./.test(r.task))
  const own = rows.filter((r) => !service.includes(r) && (r.cost_usd ?? 0) > 0)
  if (!service.length) return own
  const sum = (key: 'calls' | 'cost_usd') => service.reduce((n, r) => n + (r[key] ?? 0), 0)
  return [...own, { task: 'Порівняння з чатом і перевірки', calls: sum('calls'), cost_usd: sum('cost_usd') }]
}

export function BudgetCard({ refreshKey }: { refreshKey?: unknown }) {
  const b = useApi(() => api.budget(), [refreshKey])
  const d = b.data
  const share = d?.share ?? (d?.spent_usd !== undefined && d?.limit_usd ? d.spent_usd / d.limit_usd : 0)
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">
          Бюджет моделі
        </CardTitle>
        <CardDescription>
          Витрати на Claude API в усіх проєктах разом.
          {d?.mode === 'fake' && ' Зараз офлайн-режим: виклики не тарифікуються.'}
          {d?.mode === 'live' && ' Режим: Claude API.'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {b.loading && !d && <Spinner />}
        {b.error && !d && <ErrorState error={b.error} onRetry={b.reload} />}
        {d && (
          <div className="flex flex-col gap-4">
            <div>
              <p className="font-serif text-3xl italic">
                {formatUsd(d.spent_usd)} <span className="font-sans text-base font-normal not-italic text-muted-foreground">з {formatUsd(d.limit_usd)}</span>
              </p>
              <Progress className="mt-3" value={share * 100} label="Частка витраченого бюджету" tone={d.alert ? 'destructive' : 'primary'} />
              <p className="mt-2 text-xs text-muted-foreground">
                {(share * 100).toFixed(1)}% ліміту
                {d.run_limit_usd !== undefined && <> · ліміт на один прогін {formatUsd(d.run_limit_usd)}</>}
              </p>
              {d.alert && (
                <p role="alert" className="mt-2 text-sm text-destructive">
                  Витрати наблизилися до ліміту.
                </p>
              )}
            </div>
            {d.by_task && d.by_task.length > 0 ? (
              <Table caption="Розбивка витрат за задачами">
                <THead>
                  <TR>
                    <TH>Задача</TH>
                    <TH className="text-right">Викликів</TH>
                    <TH className="text-right">Вартість</TH>
                  </TR>
                </THead>
                <TBody>
                  {byTask(d.by_task).map((t) => (
                    <TR key={t.task}>
                      <TD>{TASK_LABELS[t.task] ?? t.task}</TD>
                      <TD className="text-right tabular-nums">{t.calls ?? '—'}</TD>
                      <TD className="text-right tabular-nums">{formatUsd(t.cost_usd)}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            ) : (
              <p className="text-sm text-muted-foreground">Викликів моделі ще не було.</p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
