import { useMemo, useState } from 'react'
import { NavLink, Outlet, useParams, Link, useLocation } from 'react-router-dom'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import {
  LayoutDashboard, ClipboardCheck, Database, BookOpen, Radar, Split, ListChecks, MessagesSquare,
  Library, Lightbulb, Swords, Globe, ScrollText, FileText, Menu, X, LogOut, ChevronLeft, Layers, FlaskConical, Settings,
} from 'lucide-react'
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
  icon: typeof LayoutDashboard
  end?: boolean
}

export const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Підготовка',
    items: [
      { to: '', label: 'Огляд', icon: LayoutDashboard, end: true },
      { to: 'plan', label: 'План і аудит', icon: ClipboardCheck },
      { to: 'data', label: 'Дані', icon: Database },
    ],
  },
  {
    title: 'Аналіз',
    items: [
      { to: 'codebook', label: 'Кодбук', icon: BookOpen },
      { to: 'insights', label: 'Глибинний шар', icon: Layers },
      { to: 'signals', label: 'Сигнали', icon: Radar },
      { to: 'alternatives', label: 'Альтернативи', icon: Split },
      { to: 'wave2', label: 'Друга хвиля', icon: ListChecks },
    ],
  },
  {
    title: 'Контекст',
    items: [
      { to: 'chat', label: 'Чат', icon: MessagesSquare },
      { to: 'knowledge', label: 'База знань', icon: Library },
      { to: 'ideas', label: 'Банк ідей', icon: Lightbulb },
      { to: 'competitors', label: 'Конкуренти', icon: Swords },
      { to: 'research', label: 'Інтернет', icon: Globe },
    ],
  },
  {
    title: 'Рішення',
    items: [
      { to: 'decisions', label: 'Журнал рішень', icon: ScrollText },
      { to: 'report', label: 'Звіт', icon: FileText },
    ],
  },
  {
    title: 'Система',
    items: [
      { to: 'methods', label: 'Методики', icon: FlaskConical },
      { to: 'settings', label: 'Налаштування', icon: Settings },
    ],
  },
]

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
    <nav aria-label="Розділи проєкту" className="flex flex-col gap-5">
      {NAV_GROUPS.map((g) => (
        <div key={g.title} role="group" aria-labelledby={`nav-${g.title}`}>
          <p id={`nav-${g.title}`} className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/80">
            {g.title}
          </p>
          <div className="flex flex-col gap-0.5">
            {g.items.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to ? `/projects/${projectId}/${to}` : `/projects/${projectId}`}
                end={end}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-md px-3 py-1.5 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                    isActive ? 'bg-accent-soft font-medium text-primary' : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                  )
                }
              >
                <Icon className="size-4 shrink-0" aria-hidden />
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
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-border bg-card/50 lg:flex">
          <div className="px-5 py-5">
            <Link to="/projects" aria-label="Сонар — до списку проєктів">
              <Logo />
            </Link>
          </div>
          <div className="flex-1 overflow-y-auto px-3 pb-4">{nav}</div>
          <div className="border-t border-border px-4 py-3 text-xs text-muted-foreground">
            <p className="truncate" title={user?.email}>
              {user?.name || user?.email}
            </p>
          </div>
        </aside>

        {/* Мобільне меню */}
        {open && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Меню розділів">
            <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
            <div className="absolute inset-y-0 left-0 flex w-72 flex-col overflow-y-auto bg-card p-4 shadow-xl">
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
          <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur">
            <div className="flex items-center gap-3 px-4 py-3 sm:px-8">
              <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(true)} aria-label="Відкрити меню розділів">
                <Menu aria-hidden />
              </Button>
              <Link to="/projects" className="hidden items-center gap-1 text-sm text-muted-foreground hover:text-foreground sm:flex">
                <ChevronLeft className="size-4" aria-hidden /> Проєкти
              </Link>
              <span className="hidden text-muted-foreground sm:inline" aria-hidden>
                /
              </span>
              <p className="min-w-0 flex-1 truncate font-medium">{project.data?.name ?? (project.loading ? '…' : `Проєкт ${projectId}`)}</p>
              {project.data?.role && <Badge variant="muted">{ROLE_LABELS[String(project.data.role)] ?? String(project.data.role)}</Badge>}
              <ThemeToggle />
              <Button variant="ghost" size="sm" onClick={logout}>
                <LogOut aria-hidden /> <span className="hidden sm:inline">Вийти</span>
              </Button>
            </div>
            <OfflineBanner compact className="border-x-0 border-b-0" />
          </header>
          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-8">
            {project.error && !project.data && (
              <p role="alert" className="mb-6 rounded-md border border-destructive/40 bg-destructive/5 px-4 py-2 text-sm">
                Не вдалося завантажити проєкт: {project.error.message}
              </p>
            )}
            <ErrorBoundary scope="route" key={loc.pathname}>
              <Outlet />
            </ErrorBoundary>
          </main>
        </div>
      </div>
    </ProjectContext.Provider>
  )
}
