import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { cn } from '@/lib/utils'

/** Банер офлайн-режиму: коли бекенд працює без Claude API (budget.mode = "fake"). */
export function OfflineBanner({ className, compact = false, refreshKey }: { className?: string; compact?: boolean; refreshKey?: unknown }) {
  const b = useApi(() => api.budget(), [refreshKey])
  if (b.data?.mode !== 'fake') return null
  return (
    <div role="note" className={cn('bg-accent-soft text-foreground', compact ? 'px-6 py-2 lg:px-16' : 'rounded-md px-6 py-4', className)}>
      <p>
        <span className="font-semibold">Офлайн-режим:</span> правила за ключовими словами, це не аналіз. Висновки на цих даних не використовуй.
      </p>
    </div>
  )
}
