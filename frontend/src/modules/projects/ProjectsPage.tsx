import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Database, LogOut, Pencil, Plus, Trash2 } from 'lucide-react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { PIPELINE_STATUS, normalizePipeline } from '../pipeline/model'
import { api, type Project } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useAuth } from '@/lib/auth'
import { list } from '@/lib/utils'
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

export const ROLE_LABELS: Record<string, string> = { owner: 'власник', analyst: 'аналітик', viewer: 'глядач' }

export function ProjectsPage() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const projects = useApi(() => api.projects(), [])
  const items = list<Project>(projects.data, 'projects')
  const [demoBusy, setDemoBusy] = useState<string>()
  const [demoMsg, setDemoMsg] = useState<string>()
  const [demoErr, setDemoErr] = useState<string>()

  async function loadDemo(p: Project) {
    setDemoBusy(String(p.id))
    setDemoErr(undefined)
    setDemoMsg(undefined)
    try {
      await api.loadDemo(p.id)
      setDemoMsg(`Демо-набір завантажено в «${p.name}». Відкрийте проєкт і запустіть конвеєр.`)
      await projects.reload()
    } catch (e) {
      setDemoErr((e as Error).message)
    } finally {
      setDemoBusy(undefined)
    }
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <Logo />
          <div className="flex items-center gap-2">
            <span className="hidden text-sm text-muted-foreground sm:inline">{user?.name || user?.email}</span>
            <ThemeToggle />
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut aria-hidden /> Вийти
            </Button>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-5xl px-6 py-12">
        <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-serif text-3xl font-semibold">Проєкти</h1>
            <p className="mt-2 max-w-2xl text-muted-foreground">
              Кожен проєкт — одне дослідження аудиторії: план, сирі дані, кодбук, сигнали з доказами і журнал рішень команди.
            </p>
          </div>
          <CreateProjectDialog onCreated={(p) => nav(`/projects/${p.id}?start=1`)} />
        </div>

        <div aria-live="polite" className="mb-4 space-y-2">
          {demoMsg && <p className="rounded-md bg-accent-soft px-4 py-2 text-sm text-primary">{demoMsg}</p>}
          <InlineError message={demoErr} />
        </div>

        <DataState
          loading={projects.loading}
          error={projects.error}
          empty={items.length === 0}
          onRetry={projects.reload}
          emptyTitle="Ще немає проєктів"
          emptyHint="Створіть проєкт, а потім завантажте в нього демо-набір: 30 форм, 8 інтерв’ю і 3 розшифровки."
        >
          <ul className="grid gap-4 md:grid-cols-2">
            {items.map((p) => (
              <li key={String(p.id)}>
                <ProjectCard p={p} onChanged={projects.reload} demoBusy={demoBusy === String(p.id)} onDemo={() => loadDemo(p)} />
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
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    try {
      const p = await api.createProject(name.trim(), description.trim())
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
          <Plus aria-hidden /> Новий проєкт
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Новий проєкт</DialogTitle>
          <DialogDescription>Після створення відкриється покроковий старт: ДНК бренду → план → дані → запуск.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label="Назва" htmlFor="pname">
            <Input id="pname" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Напр., Бренд колгот — дослідження 2027" />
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

/** Що робити далі — за станом конвеєра. Лише опис, без порад щодо бізнесу. */
function nextStep(st: ReturnType<typeof normalizePipeline>, respondents: number | undefined): string {
  if (respondents === 0) return 'Далі: ДНК бренду, план і дані — покроковий старт усередині проєкту.'
  const status = (st.status ?? '').toLowerCase()
  if (st.gate) return `Далі: рішення команди — «${st.gate.title}».`
  if (status === 'running' || st.running) return 'Конвеєр зараз працює.'
  if (status === 'failed') return 'Етап завершився з помилкою — подивіться «Огляд».'
  if (status === 'done') return 'Конвеєр завершено: звіт і друга хвиля готові до перегляду.'
  const firstPending = st.stages.find((s) => s.status === 'pending')
  return firstPending ? `Далі: запуск етапу «${firstPending.label}».` : 'Відкрийте «Огляд», щоб продовжити.'
}

function ProjectCard({ p, onChanged, demoBusy, onDemo }: { p: Project; onChanged: () => void; demoBusy: boolean; onDemo: () => void }) {
  const pipe = useApi(() => api.pipeline(p.id), [p.id])
  const resp = useApi(() => api.respondents(p.id), [p.id])
  const st = normalizePipeline(pipe.data)
  const nResp = resp.loading || resp.error ? undefined : list(resp.data, 'respondents').length
  const done = st.stages.filter((s) => s.status === 'done').length
  const [renaming, setRenaming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [demoAsk, setDemoAsk] = useState(false)
  const [newName, setNewName] = useState(p.name)
  const canEdit = p.role !== 'viewer'
  const isOwner = p.role === 'owner'
  const status = (st.status ?? '').toLowerCase()
  return (
    <Card className="flex h-full flex-col">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle as="h2" className="text-lg">
            <Link to={`/projects/${p.id}`} className="hover:underline">
              {p.name}
            </Link>
          </CardTitle>
          {p.role && <Badge variant="muted">{ROLE_LABELS[String(p.role)] ?? String(p.role)}</Badge>}
        </div>
        {p.description && <CardDescription>{p.description}</CardDescription>}
      </CardHeader>
      <CardContent className="flex-1 space-y-2 text-sm">
        {pipe.loading ? (
          <p className="text-muted-foreground">Перевіряємо стан…</p>
        ) : pipe.error ? (
          <p className="text-muted-foreground">Стан конвеєра недоступний.</p>
        ) : (
          <>
            <p className="flex flex-wrap items-center gap-2">
              <Badge variant={status === 'failed' ? 'destructive' : status === 'waiting' ? 'accent' : 'outline'}>{PIPELINE_STATUS[status] ?? (status || 'не запускався')}</Badge>
              <span className="text-muted-foreground">
                {done} з {st.stages.length} етапів
                {nResp !== undefined && ` · ${nResp} респонд.`}
              </span>
            </p>
            <p className="text-muted-foreground">{nextStep(st, nResp)}</p>
          </>
        )}
      </CardContent>
      <CardFooter className="flex-wrap">
        <Button asChild>
          <Link to={`/projects/${p.id}${nResp === 0 ? '?start=1' : ''}`}>
            Відкрити <ArrowRight aria-hidden />
          </Link>
        </Button>
        {canEdit && (
          <Button variant="outline" onClick={() => (nResp === 0 ? onDemo() : setDemoAsk(true))} disabled={demoBusy || nResp === undefined}>
            <Database aria-hidden />
            {demoBusy ? 'Завантажуємо…' : 'Демо-набір'}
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
          description="Буде видалено дані респондентів, кодбук, сигнали, рішення й звіти. Відновити не вийде."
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
      {demoAsk && (
        <ConfirmDialog
          title="Замінити дані демо-набором?"
          description={`У проєкті вже є ${nResp ?? 'якісь'} респондентів і результати аналізу. Демо-набір замінить дані, кодбук і результати етапів; журнал рішень залишиться.`}
          confirmLabel="Замінити даними демо"
          destructive
          onConfirm={async () => onDemo()}
          onClose={() => setDemoAsk(false)}
        />
      )}
    </Card>
  )
}
