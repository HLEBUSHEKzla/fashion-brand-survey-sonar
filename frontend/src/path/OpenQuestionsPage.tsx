import { Link } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { list } from '@/lib/utils'
import { pathApi } from './api'
import { Trouble } from './bits'

/** Усе, на що відповіли «Не знаю». До кожного видно, коли без відповіді вже не можна. */
export function OpenQuestionsPage() {
  const { id } = useProject()
  const q = useApi(() => pathApi(id).get('/journey/open-questions'), [id])
  useTitle('Без відповіді')
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  const rows = list<Loose>(q.data, 'items', 'questions')
  return (
    <div className="flex max-w-2xl flex-col gap-8">
      <h1 className="display-1">на що ще немає відповіді</h1>
      {!rows.length && <p className="text-lg">Таких запитань немає.</p>}
      <ul className="flex flex-col gap-6">
        {rows.map((r) => (
          <li key={`${r.question_id}-${r.who ?? ''}`} className="flex flex-col gap-1">
            <Link to={`/projects/${id}/steps/${r.step}/prepare?q=${r.question_id}`} className="text-lg font-bold underline underline-offset-4">
              {r.text ?? r.question}
            </Link>
            <span className="text-muted-foreground">
              {r.who ? `${r.who}. ` : ''}
              {r.needed_at ? `Знадобиться на зустрічі ${r.needed_at}` : ''}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
