import { Link } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import { Trouble } from './bits'
import { openTo } from './StepPage'

/** Усе, на що відповіли «Не знаю». До кожного видно, коли без відповіді вже не можна. */
export function OpenQuestionsPage() {
  const { id } = useProject()
  const q = useApi(() => pathApi(id).openQuestions(), [id])
  useTitle('Без відповіді')
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  const rows = q.data
  return (
    <div className="flex max-w-2xl flex-col gap-8">
      <h1 className="display-1">на що ще немає відповіді</h1>
      {!rows.length && <p className="text-lg">Таких запитань немає.</p>}
      <ul className="flex flex-col gap-6">
        {rows.map((r) => (
          <li key={`${r.question_id}-${r.who}`} className="flex flex-col gap-1">
            <Link to={openTo(id, r)} className="text-lg font-bold underline underline-offset-4">
              {r.text}
            </Link>
            <span className="text-muted-foreground">
              {r.mine ? 'Твоє «Не знаю»' : `Не знає: ${r.who}`}. Знадобиться на зустрічі {r.needed_at}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
