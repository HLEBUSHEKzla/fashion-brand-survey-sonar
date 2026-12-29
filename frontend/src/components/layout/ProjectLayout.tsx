import { useMemo, useRef, useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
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
import { ROLE_LABELS } from '@/lib/roles'
import { isPath, PathNav } from '@/path/PathNav'

interface NavItem {
  to: string
  label: string
}

export const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Підготовка',
    items: [
      { to: 'overview', label: 'Огляд' },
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


export function ProjectLayout() {
  const { projectId = '' } = useParams()
  const { user, logout } = useAuth()
  const project = useApi(() => api.project(projectId), [projectId])
  const [open, setOpen] = useState(false)
  const menuBtn = useRef<HTMLButtonElement>(null)
  const openedAt = useRef('')
  const loc = useLocation()

  const ctx = useMemo(
    () => ({
      id: projectId,
      project: project.data,
      reload: project.reload,
      canEdit: !!project.data && ['owner', 'analyst'].includes(String(project.data.role)),
      canTake: !!project.data && project.data.role !== 'viewer',
    }),
    [projectId, project.data, project.reload],
  )

  const onPath = isPath(loc.pathname)
  const meeting = /\/steps\/\d+\/meeting$/.test(loc.pathname) // спільний екран: меню не відволікає
  const close = () => setOpen(false)

  const nav = onPath ? (
    <PathNav onGo={close} />
  ) : (
    <nav aria-label="Режим дослідника" className="flex flex-col gap-8">
      <Link to={`/projects/${projectId}`} onClick={close} className="w-fit font-bold underline decoration-2 underline-offset-8">
        Повернутися до шляху
      </Link>
      {NAV_GROUPS.map((g) => (
        <div key={g.title} role="group" aria-labelledby={`nav-${g.title}`}>
          <p id={`nav-${g.title}`} className="label-caps mb-3 text-muted-foreground">
            {g.title}
          </p>
          <div className="flex flex-col">
            {g.items.map(({ to, label }) => (
              <NavLink
                key={to}
                to={`/projects/${projectId}/${to}`}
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
        <aside className={cn('sticky top-0 hidden h-screen w-72 shrink-0 flex-col border-r border-border', !meeting && 'lg:flex')}>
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
        <DialogPrimitive.Root open={open} onOpenChange={setOpen}>
          <DialogPrimitive.Portal>
            <DialogPrimitive.Overlay className={cn('fixed inset-0 z-40 bg-ink/60', !meeting && 'lg:hidden')} />
            <DialogPrimitive.Content
              aria-describedby={undefined}
              onCloseAutoFocus={(e) => {
                e.preventDefault()
                // Закрили без переходу — назад на кнопку меню; перейшли на інший екран — на його вміст.
                if (openedAt.current === window.location.pathname) menuBtn.current?.focus()
                else document.getElementById('main')?.focus({ preventScroll: true })
              }}
              className={cn('fixed inset-y-0 left-0 z-40 flex w-80 max-w-[85vw] flex-col overflow-y-auto bg-background p-6 text-foreground', !meeting && 'lg:hidden')}
            >
              <DialogPrimitive.Title className="sr-only">Меню розділів</DialogPrimitive.Title>
              <div className="mb-4 flex items-center justify-between">
                <Logo />
                <Button variant="ghost" size="icon" onClick={() => setOpen(false)} aria-label="Закрити меню">
                  <X aria-hidden />
                </Button>
              </div>
              <Link to="/projects" className="mb-6 w-fit font-bold underline decoration-2 underline-offset-8">
                Усі проєкти
              </Link>
              {nav}
            </DialogPrimitive.Content>
          </DialogPrimitive.Portal>
        </DialogPrimitive.Root>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 border-b border-border bg-background">
            <div className="flex items-center gap-4 px-6 py-3 lg:px-16">
              <Button variant="ghost" size="icon" ref={menuBtn} className={cn(!meeting && 'lg:hidden')} onClick={() => { openedAt.current = loc.pathname; setOpen(true) }} aria-label="Відкрити меню розділів">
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
          <main id="main" tabIndex={-1} className="w-full outline-none max-w-7xl flex-1 px-6 py-10 lg:px-16 lg:py-16">
            {project.error && !project.data && (
              <div role="alert" className="flex flex-col items-start gap-6">
                <h1 className="display-1">
                  проєкт <em>не відкрився</em>
                </h1>
                <p className="text-lg text-muted-foreground">{project.error.message}</p>
                <div className="flex flex-wrap gap-4">
                  <Button asChild>
                    <Link to="/projects">До списку проєктів</Link>
                  </Button>
                  <Button variant="outline" onClick={() => void project.reload()}>
                    Спробувати ще раз
                  </Button>
                </div>
              </div>
            )}
            {!(project.error && !project.data) && (
            <ErrorBoundary scope="route" key={loc.pathname}>
              <div className="page-fade">
                <Outlet />
              </div>
            </ErrorBoundary>
            )}
          </main>
        </div>
      </div>
    </ProjectContext.Provider>
  )
}
