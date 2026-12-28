import { useMemo, useState } from 'react'
import { NavLink, Outlet, useParams, Link, useLocation } from 'react-router-dom'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { Menu, X } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useAuth } from '@/lib/auth'
import { ProjectContext } from '@/lib/project'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { OfflineBanner } from '@/components/OfflineBanner'

interface NavItem {
  to: string
  label: string
  end?: boolean
}

export const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Підготовка',
    items: [
      { to: '', label: 'Огляд', end: true },
      { to: 'plan', label: 'План і аудит' },
      { to: 'data', label: 'Дані' },
    ],
  },
  {
    title: 'Аналіз',
    items: [
      { to: 'codebook', label: 'Кодбук' },
      { to: 'insights', label: 'Глибинний шар' },
      { to: 'signals', label: 'Сигнали' },
      { to: 'alternatives', label: 'Альтернативи' },
      { to: 'wave2', label: 'Друга хвиля' },
    ],
  },
  {
    title: 'Контекст',
    items: [
      { to: 'chat', label: 'Чат' },
      { to: 'knowledge', label: 'База знань' },
      { to: 'ideas', label: 'Банк ідей' },
      { to: 'competitors', label: 'Конкуренти' },
      { to: 'research', label: 'Інтернет' },
    ],
  },
  {
    title: 'Рішення',
    items: [
      { to: 'decisions', label: 'Журнал рішень' },
      { to: 'report', label: 'Звіт' },
    ],
  },
  {
    title: 'Система',
    items: [
      { to: 'methods', label: 'Методики' },
      { to: 'settings', label: 'Налаштування' },
    ],
  },
]

/** Наскрізна нумерація розділів курсивом замість іконок. */
const NAV_NUMBER = Object.fromEntries(NAV_GROUPS.flatMap((g) => g.items).map((it, i) => [it.to, i + 1]))

const ROLE_LABELS: Record<string, string> = { owner: 'власник', analyst: 'аналітик', viewer: 'глядач' }

export function ProjectLayout() {
  const { projectId = '' } = useParams()
  const { user, logout } = useAuth()
  const project = useApi(() => api.project(projectId), [projectId])
  const [open, setOpen] = useState(false)
  const loc = useLocation()

  const ctx = useMemo(
    () => ({
      id: projectId,
      project: project.data,
      reload: project.reload,
      canEdit: (project.data?.role ?? 'owner') !== 'viewer',
    }),
    [projectId, project.data, project.reload],
  )

  const nav = (
    <nav aria-label="Розділи проєкту" className="flex flex-col gap-8">
      {NAV_GROUPS.map((g) => (
        <div key={g.title} role="group" aria-labelledby={`nav-${g.title}`}>
          <p id={`nav-${g.title}`} className="label-caps mb-3 text-muted-foreground">
            {g.title}
          </p>
          <div className="flex flex-col">
            {g.items.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to ? `/projects/${projectId}/${to}` : `/projects/${projectId}`}
                end={end}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'flex items-baseline gap-3 py-1 focus-visible:outline-2 focus-visible:outline-ring',
                    isActive ? 'font-bold text-foreground [&_.nav-num]:text-primary' : 'text-muted-foreground hover:text-foreground',
                  )
                }
              >
                <span className="nav-num w-6 shrink-0 font-serif text-xl italic" aria-hidden>
                  {NAV_NUMBER[to]}
                </span>
                {label}
              </NavLink>
            ))}
          </div>
        </div>
      ))}
    </nav>
  )

  return (
    <ProjectContext.Provider value={ctx}>
      <div className="flex min-h-screen">
        {/* Бічна панель (десктоп) */}
        <aside className="sticky top-0 hidden h-screen w-72 shrink-0 flex-col border-r border-border lg:flex">
          <div className="px-8 py-6">
            <Link to="/projects" aria-label="Сонар — до списку проєктів">
              <Logo />
            </Link>
          </div>
          <div className="flex-1 overflow-y-auto px-8 pb-8">{nav}</div>
          <div className="border-t border-border px-8 py-4 text-muted-foreground">
            <p className="truncate" title={user?.email}>
              {user?.name || user?.email}
            </p>
          </div>
        </aside>

        {/* Мобільне меню */}
        {open && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Меню розділів">
            <div className="absolute inset-0 bg-ink/60" onClick={() => setOpen(false)} />
            <div className="absolute inset-y-0 left-0 flex w-80 flex-col overflow-y-auto bg-background p-6">
              <div className="mb-4 flex items-center justify-between">
                <Logo />
                <Button variant="ghost" size="icon" onClick={() => setOpen(false)} aria-label="Закрити меню">
                  <X aria-hidden />
                </Button>
              </div>
              {nav}
            </div>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 border-b border-border bg-background">
            <div className="flex items-center gap-4 px-6 py-3 lg:px-16">
              <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(true)} aria-label="Відкрити меню розділів">
                <Menu aria-hidden />
              </Button>
              <Link to="/projects" className="hidden text-muted-foreground hover:text-foreground sm:block">
                Проєкти
              </Link>
              <span className="hidden text-muted-foreground sm:inline" aria-hidden>
                /
              </span>
              <p className="min-w-0 flex-1 truncate font-medium">{project.data?.name ?? (project.loading ? '…' : `Проєкт ${projectId}`)}</p>
              {project.data?.role && <Badge variant="muted" className="max-sm:hidden">{ROLE_LABELS[String(project.data.role)] ?? String(project.data.role)}</Badge>}
              <ThemeToggle />
              <Button variant="ghost" size="sm" onClick={logout}>
                Вийти
              </Button>
            </div>
            <OfflineBanner compact />
          </header>
          <main id="main" className="w-full max-w-7xl flex-1 px-6 py-10 lg:px-16 lg:py-16">
            {project.error && !project.data && (
              <p role="alert" className="mb-6 text-destructive">
                Не вдалося завантажити проєкт: {project.error.message}
              </p>
            )}
            <ErrorBoundary scope="route" key={loc.pathname}>
              <div className="page-fade">
                <Outlet />
              </div>
            </ErrorBoundary>
          </main>
        </div>
      </div>
    </ProjectContext.Provider>
  )
}
