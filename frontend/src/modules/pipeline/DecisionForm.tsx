import { useId, useState, type FormEvent } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { InlineError } from '@/components/states'
import { cn } from '@/lib/utils'
import type { GateOption } from './model'

/**
 * Форма рішення людини. Принцип «спершу думка команди»: необов'язкове поле власної гіпотези
 * стоїть першим; вибір і обов'язкова причина йдуть у журнал рішень.
 */
export function DecisionForm({
  projectId,
  gate,
  options,
  onDone,
  submitLabel = 'Записати рішення',
  askOwnView = true,
  disabled,
}: {
  projectId: string
  gate: string
  options: GateOption[]
  onDone?: () => void
  submitLabel?: string
  askOwnView?: boolean
  disabled?: boolean
}) {
  const uid = useId()
  const [choice, setChoice] = useState('')
  const [reason, setReason] = useState('')
  const [ownView, setOwnView] = useState('')
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!choice) return setError('Оберіть варіант рішення')
    if (reason.trim().length < 3) return setError('Причина обов’язкова: вона потрапить у журнал рішень')
    setPending(true)
    setError(undefined)
    try {
      await api.decide(projectId, { gate, choice, reason: reason.trim(), own_opinion: ownView.trim() || undefined })
      setDone(true)
      onDone?.()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setPending(false)
    }
  }

  if (done) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm">
        <CheckCircle2 className="size-4 text-[var(--ev-behavior-fg)]" aria-hidden />
        Рішення записано в журнал. Можна продовжити конвеєр.
      </p>
    )
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" aria-label="Рішення людини">
      {askOwnView && (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${uid}-own`}>Спершу — ваша власна думка (необов’язково)</Label>
          <Textarea
            id={`${uid}-own`}
            value={ownView}
            onChange={(e) => setOwnView(e.target.value)}
            placeholder="Що ви очікуєте побачити або яку гіпотезу маєте — до того, як дивитися розбір системи"
            className="min-h-[64px]"
          />
        </div>
      )}
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">Рішення</legend>
        {options.map((o) => (
          <label
            key={o.value}
            className={cn(
              'flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2 text-sm transition-colors focus-within:outline-2 focus-within:outline-ring',
              choice === o.value ? 'border-primary bg-accent-soft' : 'border-border hover:bg-muted',
            )}
          >
            <input type="radio" name={`${uid}-choice`} value={o.value} checked={choice === o.value} onChange={() => setChoice(o.value)} className="accent-[var(--primary)]" />
            {o.label}
          </label>
        ))}
      </fieldset>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${uid}-reason`}>
          Причина <span aria-hidden className="text-destructive">*</span>
        </Label>
        <Textarea id={`${uid}-reason`} required aria-required value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Чому саме так? На які докази спираєтесь?" />
      </div>
      <InlineError message={error} />
      <div>
        <Button type="submit" disabled={pending || disabled}>
          {pending ? 'Записуємо…' : submitLabel}
        </Button>
        <p className="mt-2 text-xs text-muted-foreground">Рішення лише відкриває наступний етап; сам етап запускається кнопкою «Запустити / продовжити».</p>
      </div>
    </form>
  )
}
