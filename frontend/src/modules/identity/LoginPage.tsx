import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { InlineError } from '@/components/states'
import { Logo } from '@/components/Logo'
import { useGround } from '@/lib/theme'
import { useTitle } from '@/lib/title'

export function LoginPage() {
  useGround('ink')
  useTitle('Вхід')
  const { user, login } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)

  const from = (loc.state as { from?: string } | null)?.from ?? '/projects'
  if (user) return <Navigate to={from} replace />

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(undefined)
    setPending(true)
    try {
      await login(email.trim(), password)
      nav(from, { replace: true })
    } catch (err) {
      setError((err as Error).message || 'Не вдалося увійти')
    } finally {
      setPending(false)
    }
  }

  return (
    <main id="main" className="page-fade flex min-h-screen flex-col gap-16 p-6 lg:p-16">
      <div>
        <Logo />
        <h1 className="display-1 mt-10 max-w-4xl">
          почуй свою <em>аудиторію</em>
        </h1>
        <p className="mt-6 max-w-xl text-lg text-muted-foreground">Що люди сказали насправді — і що з цим робити далі. Вирішує команда.</p>
      </div>
      <div className="mt-auto w-full max-w-md">
        <h2 className="mb-2 font-serif text-2xl italic">Вхід</h2>
        <p className="mb-6 text-muted-foreground">Обліковий запис видає власник проєкту.</p>
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          <Field label="Email" htmlFor="email">
            <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
          </Field>
          <Field label="Пароль" htmlFor="password">
            <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <InlineError message={error} />
          <Button type="submit" disabled={pending || !email || !password}>
            {pending ? 'Входимо…' : 'Увійти'}
          </Button>
        </form>
      </div>
    </main>
  )
}
