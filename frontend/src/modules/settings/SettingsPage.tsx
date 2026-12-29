import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useAuth } from '@/lib/auth'
import { useProject } from '@/lib/project'
import { formatDate, formatUsd, list, num, str, type Loose } from '@/lib/utils'
import { PageHeader, Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { ROLE_LABELS } from '@/lib/roles'
import { Packs } from '../../path/Packs'
import { BudgetCard } from '../pipeline/BudgetCard'

const ROLES = [
  { value: 'viewer', label: 'Глядач — лише перегляд' },
  { value: 'founder', label: 'Засновник — запитання й зустрічі' },
  { value: 'analyst', label: 'Ведучий — ще й дані та розбір' },
  { value: 'owner', label: 'Власник — учасники й видалення' },
]

export function SettingsPage() {
  const { id, project } = useProject()
  const isOwner = project?.role === 'owner'
  return (
    <>
      <PageHeader label="Налаштування" title="налаштуй під *себе*" description="Проєкт, учасники й ролі, пароль, бюджет моделі та журнал викликів." />
      <div className="mb-16 grid gap-8 lg:grid-cols-2">
        <ProjectSettings projectId={id} isOwner={isOwner} />
        <PasswordCard />
      </div>
      <Members projectId={id} isOwner={isOwner} />
      <Section title="Додаткові запитання" description="Набори, які додають кілька запитань до кроків шляху. Відповіді не зникають, навіть якщо набір вимкнути." id="packs-h">
        <Packs />
      </Section>
      <Section title="Бюджет і виклики моделі" id="budget-h">
        <div className="grid gap-8 xl:grid-cols-[360px_minmax(0,1fr)]">
          <BudgetCard />
          <CallsTable />
        </div>
      </Section>
    </>
  )
}

function ProjectSettings({ projectId, isOwner }: { projectId: string; isOwner: boolean }) {
  const { project, reload, canEdit } = useProject()
  const nav = useNavigate()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('')
  const [msg, setMsg] = useState<string>()
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  const [deleting, setDeleting] = useState(false)
  useEffect(() => {
    setName(project?.name ?? '')
    setDescription(project?.description ?? '')
    setCategory(project?.category ?? '')
  }, [project])
  async function save(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      await api.patchProject(projectId, { name: name.trim(), description: description.trim(), category: category.trim() })
      setMsg('Збережено.')
      await reload()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">Проєкт</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} className="flex flex-col gap-3">
          <Field label="Назва" htmlFor="s-name">
            <Input id="s-name" value={name} onChange={(e) => setName(e.target.value)} disabled={!canEdit} required />
          </Field>
          <Field label="Що ви робите" htmlFor="s-cat" hint="Одним-двома словами: сумки, дощовики, прикраси. Звідси Сонар бере назву товару для анкети, пошуку й порад.">
            <Input id="s-cat" value={category} maxLength={120} onChange={(e) => setCategory(e.target.value)} disabled={!canEdit} />
          </Field>
          <Field label="Опис" htmlFor="s-desc">
            <Textarea id="s-desc" value={description} onChange={(e) => setDescription(e.target.value)} disabled={!canEdit} className="min-h-[70px]" />
          </Field>
          <InlineError message={error} />
          {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <Button type="submit" disabled={pending || !name.trim()}>
                {pending ? 'Зберігаємо…' : 'Зберегти'}
              </Button>
            )}
            {isOwner && (
              <Button type="button" variant="outline" className="text-destructive" onClick={() => setDeleting(true)}>
                Видалити проєкт
              </Button>
            )}
          </div>
          {!isOwner && <p className="text-xs text-muted-foreground">Видалити проєкт може лише власник.</p>}
        </form>
      </CardContent>
      {deleting && project && (
        <ConfirmDialog
          title="Видалити проєкт назавжди?"
          description="Буде видалено дані респондентів, кодбук, сигнали, рішення й звіти. Відновити не вийде."
          confirmLabel="Видалити назавжди"
          destructive
          typeToConfirm={project.name}
          onConfirm={async () => {
            await api.deleteProject(projectId, project.name)
            nav('/projects', { replace: true })
          }}
          onClose={() => setDeleting(false)}
        />
      )}
    </Card>
  )
}

function PasswordCard() {
  const [oldPw, setOldPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [again, setAgain] = useState('')
  const [msg, setMsg] = useState<string>()
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setMsg(undefined)
    if (newPw.length < 10) return setError('Новий пароль — щонайменше 10 символів')
    if (newPw !== again) return setError('Паролі не збігаються')
    setPending(true)
    setError(undefined)
    try {
      await api.changePassword(oldPw, newPw)
      setMsg('Пароль змінено.')
      setOldPw('')
      setNewPw('')
      setAgain('')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">
          Зміна пароля
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Поточний пароль" htmlFor="pw-old">
            <Input id="pw-old" type="password" autoComplete="current-password" value={oldPw} onChange={(e) => setOldPw(e.target.value)} required />
          </Field>
          <Field label="Новий пароль" htmlFor="pw-new" hint="Щонайменше 10 символів.">
            <Input id="pw-new" type="password" autoComplete="new-password" value={newPw} onChange={(e) => setNewPw(e.target.value)} required />
          </Field>
          <Field label="Повтори новий пароль" htmlFor="pw-again">
            <Input id="pw-again" type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} required />
          </Field>
          <InlineError message={error} />
          {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
          <div>
            <Button type="submit" disabled={pending || !oldPw || !newPw}>
              {pending ? 'Змінюємо…' : 'Змінити пароль'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function Members({ projectId, isOwner }: { projectId: string; isOwner: boolean }) {
  const { user } = useAuth()
  const m = useApi(() => api.members(projectId), [projectId])
  const items = list<Loose>(m.data, 'members')
  const [err, setErr] = useState<string>()
  const [removing, setRemoving] = useState<Loose | null>(null)
  async function changeRole(uid: string, role: string) {
    setErr(undefined)
    try {
      await api.patchMember(projectId, uid, role)
      await m.reload()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <Section title="Учасники й ролі" description="Засновник відповідає на запитання кроків і вирішує на зустрічах. Ведучий бачить ще й режим дослідника: дані, розбір, методики. Власник додає людей і може видалити проєкт. Глядач лише читає. Останнього власника прибрати не можна." id="members-h">
      <InlineError message={err} />
      <DataState loading={m.loading} error={m.error} empty={items.length === 0} onRetry={m.reload} emptyTitle="Учасників не знайдено">
        <Table caption="Учасники проєкту">
          <THead>
            <TR>
              <TH>Людина</TH>
              <TH>Роль</TH>
              <TH><span className="sr-only">Дії</span></TH>
            </TR>
          </THead>
          <TBody>
            {items.map((x) => {
              const uid = str(x, 'user_id', 'id') ?? ''
              const me = String(user?.id) === uid || (!!user?.email && user.email === str(x, 'email'))
              return (
                <TR key={uid}>
                  <TD>
                    <span className="font-medium">{str(x, 'name') || str(x, 'email')}</span>
                    <span className="block text-xs text-muted-foreground">
                      {str(x, 'email')}
                      {me && ' · це ти'}
                    </span>
                  </TD>
                  <TD className="w-72">
                    {isOwner ? (
                      <Select value={str(x, 'role') ?? ''} onValueChange={(v) => changeRole(uid, v)} options={ROLES} ariaLabel={`Роль для ${str(x, 'email')}`} />
                    ) : (
                      ROLE_LABELS[str(x, 'role') ?? ''] ?? str(x, 'role')
                    )}
                  </TD>
                  <TD className="text-right">
                    {isOwner && !me && (
                      <Button variant="ghost" size="sm" onClick={() => setRemoving(x)} aria-label={`Прибрати ${str(x, 'email')} з проєкту`}>
                        Прибрати
                      </Button>
                    )}
                  </TD>
                </TR>
              )
            })}
          </TBody>
        </Table>
      </DataState>
      {isOwner && <AddMember projectId={projectId} onAdded={m.reload} />}
      {removing && (
        <ConfirmDialog
          title={`Прибрати ${str(removing, 'email')} з проєкту?`}
          description="Людина втратить доступ до цього проєкту. Обліковий запис залишиться."
          confirmLabel="Прибрати"
          destructive
          onConfirm={async () => {
            await api.deleteMember(projectId, str(removing, 'user_id', 'id') ?? '')
            await m.reload()
          }}
          onClose={() => setRemoving(null)}
        />
      )}
    </Section>
  )
}

function AddMember({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [role, setRole] = useState('founder')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string>()
  const [msg, setMsg] = useState<string>()
  const [pending, setPending] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (password && password.length < 10) return setError('Пароль для нового користувача — щонайменше 10 символів')
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      await api.addMember(projectId, { email: email.trim(), name: name.trim() || undefined, role, password: password || undefined })
      setMsg(`Додано ${email.trim()}.`)
      setEmail('')
      setName('')
      setPassword('')
      onAdded()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card className="mt-6">
      <CardHeader>
        <CardTitle as="h3">
          Додати учасника
        </CardTitle>
        <CardDescription>Якщо людини ще немає в системі, задай початковий пароль (від 10 символів) і передай його окремо.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
          <Field label="Email" htmlFor="m-email">
            <Input id="m-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </Field>
          <Field label="Ім’я" htmlFor="m-name">
            <Input id="m-name" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Роль" htmlFor="m-role">
            <Select id="m-role" value={role} onValueChange={setRole} options={ROLES} />
          </Field>
          <Field label="Пароль (лише для нового користувача)" htmlFor="m-pw">
            <Input id="m-pw" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <div className="md:col-span-2">
            <InlineError message={error} />
            {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
            <Button type="submit" disabled={pending || !email.trim()} className="mt-1">
              {pending ? 'Додаємо…' : 'Додати'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function CallsTable() {
  const c = useApi(() => api.llmCalls(), [])
  const items = list<Loose>(c.data, 'calls')
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h3">Журнал викликів моделі</CardTitle>
        <CardDescription>Останні виклики цього користувача: задача, модель, токени, вартість.</CardDescription>
      </CardHeader>
      <CardContent>
        <DataState loading={c.loading} error={c.error} empty={items.length === 0} onRetry={c.reload} emptyTitle="Викликів ще не було" emptyHint="">
          <div className="max-h-[420px] overflow-y-auto">
            <Table caption="Журнал викликів моделі">
              <THead>
                <TR>
                  <TH>Коли</TH>
                  <TH>Задача</TH>
                  <TH>Модель</TH>
                  <TH className="text-right">Токени вх./вих.</TH>
                  <TH className="text-right">Вартість</TH>
                </TR>
              </THead>
              <TBody>
                {items.slice(0, 200).map((x, i) => (
                  <TR key={str(x, 'id') ?? i}>
                    <TD className="whitespace-nowrap text-xs text-muted-foreground">{formatDate(str(x, 'at', 'created_at'))}</TD>
                    <TD className="font-mono text-xs">
                      {str(x, 'task')}
                      {str(x, 'status') && str(x, 'status') !== 'ok' && <span className="block text-destructive">{str(x, 'status')}</span>}
                    </TD>
                    <TD className="text-xs">{str(x, 'model')}</TD>
                    <TD className="text-right text-xs tabular-nums">
                      {num(x, 'input', 'input_tokens') ?? 0} / {num(x, 'output', 'output_tokens') ?? 0}
                    </TD>
                    <TD className="text-right tabular-nums">{formatUsd(num(x, 'cost_usd', 'cost'))}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </div>
        </DataState>
      </CardContent>
    </Card>
  )
}
