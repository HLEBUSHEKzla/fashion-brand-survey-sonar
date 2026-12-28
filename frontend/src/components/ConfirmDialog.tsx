import { useState, type FormEvent, type ReactNode } from 'react'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'
import { Textarea } from './ui/textarea'
import { InlineError } from './states'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from './ui/dialog'

/**
 * Підтвердження небезпечної або платної дії.
 * typeToConfirm — людина має ввести точний текст (наприклад, назву проєкту);
 * askReason — обов'язкова причина, яка піде в запит.
 */
export function ConfirmDialog({
  title,
  description,
  confirmLabel = 'Підтвердити',
  destructive = false,
  typeToConfirm,
  askReason,
  onConfirm,
  onClose,
  children,
}: {
  title: string
  description?: ReactNode
  confirmLabel?: string
  destructive?: boolean
  typeToConfirm?: string
  askReason?: string
  onConfirm: (reason: string) => Promise<unknown> | unknown
  onClose: () => void
  children?: ReactNode
}) {
  const [typed, setTyped] = useState('')
  const [reason, setReason] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const blocked = (typeToConfirm !== undefined && typed.trim() !== typeToConfirm) || (askReason !== undefined && reason.trim().length < 3)

  async function go(e: FormEvent) {
    e.preventDefault()
    e.stopPropagation()
    if (pending || blocked) return
    setPending(true)
    setError(undefined)
    try {
      await onConfirm(reason.trim())
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription asChild><div>{description}</div></DialogDescription>}
        </DialogHeader>
        <form onSubmit={go} className="grid gap-6">
        {children}
        {askReason !== undefined && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="confirm-reason">{askReason}</Label>
            <Textarea id="confirm-reason" value={reason} onChange={(e) => setReason(e.target.value)} className="min-h-[70px]" />
          </div>
        )}
        {typeToConfirm !== undefined && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="confirm-type">
              Щоб підтвердити, введи: <span className="font-mono">{typeToConfirm}</span>
            </Label>
            <Input id="confirm-type" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" />
          </div>
        )}
        <InlineError message={error} />
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Скасувати
          </Button>
          <Button variant={destructive ? 'destructive' : 'default'} type="submit" disabled={pending || blocked}>
            {pending ? 'Виконуємо…' : confirmLabel}
          </Button>
        </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
