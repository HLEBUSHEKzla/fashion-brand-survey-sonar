import { Link } from 'react-router-dom'
import { cn } from '@/lib/utils'

/** Підпис біля дії, що викликає модель: вона витрачає бюджет Claude API. */
export function BudgetNote({ className }: { className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 text-xs text-muted-foreground', className)}>
      витрачає бюджет
    </span>
  )
}

/** Підказка після ручних правок: з якого етапу перезапустити конвеєр. */
export function RerunHint({ projectId, stage, stageLabel, className }: { projectId: string; stage: string; stageLabel: string; className?: string }) {
  return (
    <p role="status" className={cn('rounded-md bg-accent-soft px-6 py-4', className)}>
      Зміни враховуються лише після перерахунку. Перезапусти конвеєр з етапу «{stageLabel}» на екрані{' '}
      <Link to={`/projects/${projectId}/overview?reset=${stage}`} className="text-primary underline-offset-2 hover:underline">
        «Огляд»
      </Link>
      .
    </p>
  )
}
