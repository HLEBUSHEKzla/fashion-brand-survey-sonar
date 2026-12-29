import { Link, NavLink, useLocation } from 'react-router-dom'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { cn } from '@/lib/utils'
import { pathApi } from './api'

const PATH = /^\/projects\/[^/]+(\/(map|steps\/.*|book(\/.*)?|ask|open-questions))?\/?$/

/** Чи належить адреса шляху. Решта екранів відкривається в режимі дослідника. */
export const isPath = (pathname: string) => PATH.test(pathname)

/** Меню і є шляхом: кроки, книга бренду, «Запитати». */
export function PathNav({ onGo }: { onGo: () => void }) {
  const { id, project } = useProject()
  const loc = useLocation()
  const q = useApi(() => pathApi(id).overview(), [id, loc.pathname])
  const steps = q.data?.steps ?? []
  const row = ({ isActive }: { isActive: boolean }) => cn('flex items-baseline gap-3 py-2 focus-visible:outline-2 focus-visible:outline-ring', isActive ? 'font-bold text-foreground' : 'hover:text-foreground')
  return (
    <nav aria-label="Шлях бренду" className="flex flex-col gap-6">
      <NavLink to={`/projects/${id}/map`} onClick={onGo} className={row}>
        Увесь шлях
      </NavLink>
      <ol className="flex flex-col">
        {steps.map((s) => (
          <li key={s.n}>
            <NavLink to={`/projects/${id}/steps/${s.n}`} onClick={onGo} className={(a) => cn(row(a), s.future && !a.isActive && 'text-muted-foreground')}>
              <span aria-hidden className="w-6 shrink-0 font-serif text-xl">
                {s.n}
              </span>
              <span className="flex-1">
                {s.title}
                {(!s.future || s.later) && <span className="block font-normal text-muted-foreground">{s.later ? 'після рішення про партію' : s.state_words}</span>}
              </span>
              <span aria-hidden className={cn(s.current && 'text-primary')}>
                {s.state === 'done' ? '✓' : s.current ? '●' : ''}
              </span>
              {s.current && <span className="sr-only">, ви тут</span>}
            </NavLink>
          </li>
        ))}
      </ol>
      <div className="flex flex-col border-t border-border pt-4">
        <NavLink to={`/projects/${id}/book`} onClick={onGo} className={row}>
          Книга бренду
        </NavLink>
        <NavLink to={`/projects/${id}/ask`} onClick={onGo} className={row}>
          Запитати
        </NavLink>
      </div>
      {project && project.role !== 'founder' && (
        <Link to={`/projects/${id}/overview`} onClick={onGo} className="w-fit border-t border-border pt-4 text-muted-foreground underline underline-offset-4">
          Режим дослідника
        </Link>
      )}
    </nav>
  )
}
