import type { ReactNode } from 'react'
import { useTitle } from '@/lib/title'
import { lowerFirst } from '@/lib/utils'

/** Заголовок-думка: слово між *зірочками* стає курсивом у кольорі акценту. */
export function AccentText({ text }: { text: string }) {
  return text.split('*').map((part, i) => (i % 2 ? <em key={i}>{part}</em> : part))
}

/** Лейбл з назвою екрана + заголовок-думка + коротка чесна довідка: який метод працює і де його межі. */
export function PageHeader({
  label,
  title,
  description,
  method,
  actions,
}: {
  /** Назва розділу, як у навігації. */
  label?: string
  /** З малої літери; одне ключове слово — між *зірочками*. */
  title: string
  description?: ReactNode
  method?: ReactNode
  actions?: ReactNode
}) {
  useTitle(label)
  return (
    <header className="mb-16 flex flex-col gap-6">
      <div>
        {label && <p className="label-caps mb-4 text-primary">{label}</p>}
        <h1 className="display-1 max-w-4xl">
          <AccentText text={title} />
        </h1>
      </div>
      {description && <p className="max-w-3xl text-lg text-muted-foreground">{description}</p>}
      {actions && <div className="flex flex-wrap items-center gap-4">{actions}</div>}
      {method && (
        <details className="max-w-3xl">
          <summary className="w-fit cursor-pointer font-bold underline decoration-2 underline-offset-8">Як це працює і де межі методу</summary>
          <div className="mt-6 space-y-3 text-muted-foreground">{method}</div>
        </details>
      )}
    </header>
  )
}

export function Section({ title, description, actions, children, id }: { title: string; description?: ReactNode; actions?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="mb-16 min-w-0" aria-labelledby={id}>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id={id} className="display-2 max-w-3xl">
            {lowerFirst(title)}
          </h2>
          {description && <div className="mt-4 max-w-3xl text-muted-foreground">{description}</div>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  )
}
