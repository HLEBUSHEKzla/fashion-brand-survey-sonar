import { Link } from 'react-router-dom'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { list, pick, type Loose } from '@/lib/utils'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'

function filled(v: unknown): boolean {
  if (!v) return false
  if (typeof v === 'string') return v.trim().length > 0
  if (Array.isArray(v)) return v.length > 0
  if (typeof v === 'object') return Object.values(v as Loose).some(filled)
  return true
}

/** Покроковий старт нового проєкту: ДНК бренду → план → дані → запуск. */
export function StartSteps({ pipelineStarted, force, onRun }: { pipelineStarted: boolean; force: boolean; onRun?: () => void }) {
  const { id, project, canEdit } = useProject()
  const plan = useApi(() => api.plan(id), [id])
  const resp = useApi(() => api.respondents(id), [id])
  const brandOk = filled(pick(project, 'brand_dna'))
  const planOk = list(pick(plan.data, 'plan') ?? plan.data, 'questions').length > 0
  const dataOk = list(resp.data, 'respondents').length > 0
  const steps = [
    { done: brandOk, title: 'ДНК бренду і цілі', hint: 'Хто ми, для кого, чим відрізняємось — з цим звіряються сигнали.', to: 'plan#brand-h', cta: 'Заповнити' },
    { done: planOk, title: 'План дослідження', hint: 'Цілі, гіпотези, питання форми й інтерв’ю. Аудит підсвітить навідні питання.', to: 'plan#plan', cta: 'Скласти план' },
    { done: dataOk, title: 'Дані', hint: 'Таблиця форм (CSV або Google Таблиця), тексти інтерв’ю або готові розшифровки.', to: 'data', cta: 'Додати дані' },
    { done: pipelineStarted, title: 'Запуск аналізу', hint: 'Конвеєр іде до першої точки рішення й зупиняється. Витрачає бюджет.', to: '', cta: 'Запустити' },
  ]
  if (plan.loading || resp.loading) return null
  if (!force && steps.every((s) => s.done)) return null
  if (!force && dataOk && pipelineStarted) return null
  const current = steps.findIndex((s) => !s.done)
  return (
    <Card className="mb-16" role="region" aria-labelledby="start-h">
      <CardHeader>
        <CardTitle as="h2" id="start-h">
          Покроковий старт
        </CardTitle>
        <CardDescription>Чотири кроки від порожнього проєкту до першого розбору. Кроки можна проходити в будь-якому порядку; для швидкої спроби є демо-набір на екрані «Проєкти».</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="grid gap-8 md:grid-cols-2 2xl:grid-cols-4">
          {steps.map((s, i) => (
            <li key={s.title} className={`flex flex-col gap-3 border-t-2 pt-6 ${i === current ? 'border-primary' : 'border-border'}`} aria-current={i === current ? 'step' : undefined}>
              <p className="font-serif text-xl italic">
                <span className="block" aria-hidden>
                  {i + 1}
                </span>
                {s.title}
                {s.done && <span className="block font-sans text-base font-normal not-italic text-muted-foreground">зроблено</span>}
                <span className="sr-only">{s.done ? ' — виконано' : ' — не виконано'}</span>
              </p>
              <p className="flex-1 text-xs text-muted-foreground">{s.hint}</p>
              {canEdit &&
                (s.to === '' ? (
                  onRun && (
                    <Button size="sm" variant={i === current ? 'default' : 'outline'} onClick={onRun} disabled={!dataOk}>
                      {s.cta}
                    </Button>
                  )
                ) : (
                  <Button size="sm" variant={i === current ? 'default' : 'outline'} asChild>
                    <Link to={`/projects/${id}/${s.to}`}>{s.done ? 'Переглянути' : s.cta}</Link>
                  </Button>
                ))}
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  )
}
