import { Navigate, useLocation } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import { Trouble } from './bits'

/** Проєкт відкривається на тому кроці, де команда зараз. */
export function HomePage() {
  const { id } = useProject()
  const { search } = useLocation()
  const q = useApi(() => pathApi(id).overview(), [id])
  // старі посилання «почати» і «скинути етап» вели на огляд
  if (/[?&](start|reset)=/.test(search)) return <Navigate to={`/projects/${id}/overview${search}`} replace />
  if (q.error) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  return <Navigate to={`/projects/${id}/steps/${q.data.current}`} replace />
}
