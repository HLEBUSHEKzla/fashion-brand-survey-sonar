import { FlaskConical } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { cn } from '@/lib/utils'

/** Банер офлайн-режиму: коли бекенд працює без Claude API (budget.mode = "fake"). */
export function OfflineBanner({ className, compact = false, refreshKey }: { className?: string; compact?: boolean; refreshKey?: unknown }) {
  const b = useApi(() => api.budget(), [refreshKey])
  if (b.data?.mode !== 'fake') return null
  return (
    <div role="note" className={cn('flex items-start gap-2 border border-[var(--ev-signal-fg)]/30 bg-[var(--ev-signal-bg)] text-[var(--ev-signal-fg)]', compact ? 'px-4 py-1.5 text-xs sm:px-8' : 'rounded-md px-4 py-3 text-sm', className)}>
      <FlaskConical className={cn('shrink-0', compact ? 'mt-px size-3.5' : 'mt-0.5 size-4')} aria-hidden />
      <p>
        <span className="font-semibold">Офлайн-режим:</span> правила за ключовими словами, це не аналіз. Висновки на цих даних не використовуйте.
      </p>
    </div>
  )
}
