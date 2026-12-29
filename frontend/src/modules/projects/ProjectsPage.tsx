import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Pencil, Trash2 } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { pathApi } from '@/path/api'
import { api, type Project } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useAuth } from '@/lib/auth'
import { list } from '@/lib/utils'
import { useTitle } from '@/lib/title'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { DataState, InlineError } from '@/components/states'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { ROLE_LABELS } from '@/lib/roles'


export function ProjectsPage() {
  const { user, logout } = useAuth()
  useTitle('Проєкти')
  const nav = useNavigate()
  const projects = useApi(() => api.projects(), [])
  const items = list<Project>(projects.data, 'projects')
  const [demoBusy, setDemoBusy] = useState<string>()
  const [demoNote, setDemoNote] = useState<{ id: string; text: string; error?: boolean }>()

  async function loadDemo(p: Project) {
    setDemoBusy(String(p.id))
    setDemoNote(undefined)
    try {
      await api.loadDemo(p.id)
      setDemoNote({ id: String(p.id), text: 'Приклад завантажено. Відкрий проєкт: дані чекають на розбір.' })
      await projects.reload()
    } catch (e) {
      setDemoNote({ id: String(p.id), text: (e as Error).message, error: true })
    } finally {
      setDemoBusy(undefined)
    }
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-border">
        <div className="flex items-center justify-between px-6 py-4 lg:px-16">
          <Logo />
          <div className="flex items-center gap-2">
            <span className="hidden text-sm text-muted-foreground sm:inline">{user?.name || user?.email}</span>
            <ThemeToggle />
            <Button variant="ghost" size="sm" onClick={logout}>
              Вийти
            </Button>
          </div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="page-fade outline-none max-w-7xl px-6 py-16 lg:px-16">
        <div className="mb-16 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="label-caps mb-4 text-primary">Проєкти</p>
            <h1 className="display-1">
              твої <em>бренди</em>
            </h1>
            <p className="mt-6 max-w-2xl text-lg text-muted-foreground">
              Кожен проєкт — один бренд: від першої розмови засновників до партії й того, що після неї.
            </p>
          </div>
          <CreateProjectDialog onCreated={(p) => nav(`/projects/${p.id}`)} />
        </div>

        <DataState
          loading={projects.loading}
          error={projects.error}
          empty={items.length === 0}
          onRetry={projects.reload}
          emptyTitle="Ще немає проєктів"
          emptyHint="Створи проєкт, і Сонар поставить перші запитання."
        >
          <ul className="grid gap-8 xl:grid-cols-2">
            {items.map((p) => (
              <li key={String(p.id)}>
                <ProjectCard p={p} onChanged={projects.reload} demoBusy={demoBusy === String(p.id)} onDemo={() => loadDemo(p)} note={demoNote?.id === String(p.id) ? demoNote : undefined} />
              </li>
            ))}
          </ul>
        </DataState>
      </main>
    </div>
  )
}

function CreateProjectDialog({ onCreated }: { onCreated: (p: Project) => void }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      const p = await api.createProject(name.trim(), description.trim(), category.trim())
      setOpen(false)
      onCreated(p)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          Новий проєкт
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Новий проєкт</DialogTitle>
          <DialogDescription>Одразу відкриється перший крок: кілька запитань про те, яким буде бренд. Крім назви, усе можна вказати пізніше.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label="Назва" htmlFor="pname">
            <Input id="pname" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Робоча назва бренду" />
          </Field>
          <Field label="Що ви робите" htmlFor="pcat">
            <Input id="pcat" maxLength={120} value={category} onChange={(e) => setCategory(e.target.value)} placeholder="сумки, дощовики, прикраси" />
          </Field>
          <Field label="Опис" htmlFor="pdesc">
            <Textarea id="pdesc" value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <InlineError message={error} />
          <DialogFooter>
            <Button type="submit" disabled={pending || !name.trim()}>
              {pending ? 'Створюємо…' : 'Створити'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function ProjectCard({ p, onChanged, demoBusy, onDemo, note }: { p: Project; onChanged: () => void; demoBusy: boolean; onDemo: () => Promise<void>; note?: { text: string; error?: boolean } }) {
  const path = useApi(() => pathApi(String(p.id)).overview(), [p.id, note])
  const resp = useApi(() => api.respondents(p.id), [p.id, note])
  const nResp = resp.loading || resp.error ? undefined : list(resp.data, 'respondents').length
  const now = path.data?.steps.find((x) => x.n === path.data?.current)
  const [renaming, setRenaming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [newName, setNewName] = useState(p.name)
  const canEdit = p.role === 'owner' || p.role === 'analyst'
  const isOwner = p.role === 'owner'
  return (
    <Card className="flex h-full flex-col">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle as="h2">
            <Link to={`/projects/${p.id}`} className="hover:underline">
              {p.name}
            </Link>
          </CardTitle>
          {p.role && <Badge variant="muted">{ROLE_LABELS[String(p.role)] ?? String(p.role)}</Badge>}
        </div>
        {p.description && <CardDescription>{p.description}</CardDescription>}
      </CardHeader>
      <CardContent className="flex-1 space-y-2 text-sm">
        {path.loading ? (
          <p className="text-muted-foreground">Дивимось, де ви зупинилися…</p>
        ) : now ? (
          <>
            <p className="text-lg">
              Крок {now.n}. {now.title}
            </p>
            <p className="text-muted-foreground">{now.state_words}</p>
          </>
        ) : null}
        {note && (
          <p role={note.error ? 'alert' : 'status'} className={note.error ? 'text-destructive' : 'font-bold'}>
            {note.text}
          </p>
        )}
      </CardContent>
      <CardFooter className="flex-wrap">
        <Button asChild>
          <Link to={`/projects/${p.id}`}>
            Відкрити
          </Link>
        </Button>
        {canEdit && nResp === 0 && (
          <Button variant="outline" onClick={() => void onDemo()} disabled={demoBusy}>
            {demoBusy ? 'Завантажуємо…' : 'Спробувати на прикладі'}
          </Button>
        )}
        {canEdit && (
          <Button variant="ghost" size="icon" onClick={() => setRenaming(true)} aria-label={`Перейменувати «${p.name}»`} title="Перейменувати">
            <Pencil aria-hidden />
          </Button>
        )}
        {isOwner && (
          <Button variant="ghost" size="icon" className="text-destructive" onClick={() => setDeleting(true)} aria-label={`Видалити «${p.name}»`} title="Видалити">
            <Trash2 aria-hidden />
          </Button>
        )}
      </CardFooter>
      {renaming && (
        <ConfirmDialog
          title="Перейменувати проєкт"
          confirmLabel="Зберегти"
          onConfirm={async () => {
            if (!newName.trim()) throw new Error('Вкажи назву')
            await api.patchProject(p.id, { name: newName.trim() })
            onChanged()
          }}
          onClose={() => setRenaming(false)}
        >
          <Field label="Нова назва" htmlFor={`rn-${p.id}`}>
            <Input id={`rn-${p.id}`} value={newName} onChange={(e) => setNewName(e.target.value)} />
          </Field>
        </ConfirmDialog>
      )}
      {deleting && (
        <ConfirmDialog
          title="Видалити проєкт назавжди?"
          description="Зникнуть відповіді людей, рішення, книга бренду й розрахунки. Відновити не вийде."
          confirmLabel="Видалити назавжди"
          destructive
          typeToConfirm={p.name}
          onConfirm={async () => {
            await api.deleteProject(p.id, p.name)
            onChanged()
          }}
          onClose={() => setDeleting(false)}
        />
      )}
    </Card>
  )
}
