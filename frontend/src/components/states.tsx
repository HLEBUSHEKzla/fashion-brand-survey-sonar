import type { ReactNode } from 'react'
import { Button } from './ui/button'
import { ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'

export function Spinner({ label = 'Завантаження…', className }: { label?: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={cn('flex items-center gap-2 py-8 text-sm text-muted-foreground', className)}>
      <span>{label}</span>
    </div>
  )
}

export function EmptyState({
  title = 'Ще немає даних',
  hint = 'Запусти конвеєр на екрані «Огляд» або завантаж демо-набір.',
  children,
}: {
  title?: string
  hint?: ReactNode
  children?: ReactNode
}) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-lg border-2 border-dashed border-input p-6 lg:px-12 lg:py-10">
      <p className="font-serif text-2xl italic">{title}</p>
      {hint && <p className="max-w-2xl text-muted-foreground">{hint}</p>}
      {children && <div className="mt-2">{children}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: Error | undefined; onRetry?: () => void }) {
  if (!error) return null
  const status = error instanceof ApiError ? error.status : undefined
  if (status === 404) {
    return <EmptyState title="Ще немає даних" hint="Цей етап ще не виконано — запусти конвеєр на екрані «Огляд»." />
  }
  return (
    <div role="alert" className="flex flex-wrap items-start gap-4 border-t-2 border-destructive pt-6">
      <div className="flex-1">
        <p className="font-serif text-xl italic">Не вдалося завантажити дані</p>
        <p className="text-muted-foreground">{error.message}</p>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Повторити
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
