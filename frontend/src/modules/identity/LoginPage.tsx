import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { LogIn } from 'lucide-react'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { InlineError } from '@/components/states'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'

export function LoginPage() {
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
    <div className="flex min-h-screen flex-col">
      <div className="flex justify-end p-4">
        <ThemeToggle />
      </div>
      <main id="main" className="flex flex-1 items-center justify-center px-4 pb-24">
        <div className="w-full max-w-sm">
          <div className="mb-8 text-center">
            <Logo className="text-2xl" />
            <p className="mt-3 text-sm text-muted-foreground">Дослідження аудиторії бренду: сигнали з доказами, рішення — за командою.</p>
          </div>
          <Card>
            <CardHeader>
              <CardTitle as="h1" className="text-lg">
                Вхід
              </CardTitle>
              <CardDescription>Обліковий запис видає власник проєкту.</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
                <Field label="Email" htmlFor="email">
                  <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
                </Field>
                <Field label="Пароль" htmlFor="password">
                  <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
                </Field>
                <InlineError message={error} />
                <Button type="submit" disabled={pending || !email || !password}>
                  <LogIn aria-hidden /> {pending ? 'Входимо…' : 'Увійти'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}
