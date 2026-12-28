import { Coins, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { cn } from '@/lib/utils'

/** Підпис біля дії, що викликає модель: вона витрачає бюджет Claude API. */
export function BudgetNote({ className }: { className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 text-xs text-muted-foreground', className)}>
      <Coins className="size-3.5" aria-hidden /> витрачає бюджет
    </span>
  )
}

/** Підказка після ручних правок: з якого етапу перезапустити конвеєр. */
export function RerunHint({ projectId, stage, stageLabel, className }: { projectId: string; stage: string; stageLabel: string; className?: string }) {
  return (
    <p role="status" className={cn('flex flex-wrap items-center gap-2 rounded-md border border-border bg-muted/50 px-4 py-2 text-sm', className)}>
      <RotateCcw className="size-4 text-muted-foreground" aria-hidden />
      Зміни враховуються лише після перерахунку. Перезапустіть конвеєр з етапу «{stageLabel}» на екрані{' '}
      <Link to={`/projects/${projectId}?reset=${stage}`} className="text-primary underline-offset-2 hover:underline">
        «Огляд»
      </Link>
      .
    </p>
  )
}
