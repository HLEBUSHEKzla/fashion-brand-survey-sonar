import type { ReactNode } from 'react'
import { AlertCircle, Inbox, Loader2, RotateCw } from 'lucide-react'
import { Button } from './ui/button'
import { ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'

export function Spinner({ label = 'Завантаження…', className }: { label?: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={cn('flex items-center gap-2 py-8 text-sm text-muted-foreground', className)}>
      <Loader2 className="size-4 animate-spin" aria-hidden />
      <span>{label}</span>
    </div>
  )
}

export function EmptyState({
  title = 'Ще немає даних',
  hint = 'Запустіть конвеєр на екрані «Огляд» або завантажте демо-набір.',
  children,
}: {
  title?: string
  hint?: ReactNode
  children?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border px-6 py-12 text-center">
      <Inbox className="size-6 text-muted-foreground" aria-hidden />
      <p className="font-medium">{title}</p>
      {hint && <p className="max-w-md text-sm text-muted-foreground">{hint}</p>}
      {children && <div className="mt-2">{children}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: Error | undefined; onRetry?: () => void }) {
  if (!error) return null
  const status = error instanceof ApiError ? error.status : undefined
  if (status === 404) {
    return <EmptyState title="Ще немає даних" hint="Цей етап ще не виконано — запустіть конвеєр на екрані «Огляд»." />
  }
  return (
    <div role="alert" className="flex items-start gap-3 rounded-lg border border-destructive/40 bg-destructive/5 p-4 text-sm">
      <AlertCircle className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
      <div className="flex-1">
        <p className="font-medium">Не вдалося завантажити дані</p>
        <p className="text-muted-foreground">{error.message}</p>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCw aria-hidden /> Повторити
        </Button>
      )}
    </div>
  )
}

export function InlineError({ message }: { message?: string }) {
  if (!message) return null
  return (
    <p role="alert" className="text-sm text-destructive">
      {message}
    </p>
  )
}

/** Обгортка для типового сценарію: завантаження → помилка → порожньо → вміст. */
export function DataState({
  loading,
  error,
  empty,
  onRetry,
  emptyTitle,
  emptyHint,
  children,
}: {
  loading: boolean
  error?: Error
  empty: boolean
  onRetry?: () => void
  emptyTitle?: string
  emptyHint?: ReactNode
  children: ReactNode
}) {
  if (loading && empty) return <Spinner />
  if (error && empty) return <ErrorState error={error} onRetry={onRetry} />
  if (empty) return <EmptyState title={emptyTitle} hint={emptyHint} />
  return <>{children}</>
}
