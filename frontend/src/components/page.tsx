import type { ReactNode } from 'react'
import { Info } from 'lucide-react'

/** Заголовок екрана + коротка чесна довідка: який метод працює, наскільки точний і де межі. */
export function PageHeader({
  title,
  description,
  method,
  actions,
}: {
  title: string
  description?: ReactNode
  method?: ReactNode
  actions?: ReactNode
}) {
  return (
    <header className="mb-8 flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <h1 className="font-serif text-3xl font-semibold">{title}</h1>
          {description && <p className="mt-2 text-muted-foreground">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {method && (
        <details className="group max-w-3xl rounded-md border border-border bg-muted/40 px-4 py-2 text-sm">
          <summary className="flex cursor-pointer list-none items-center gap-2 font-medium text-muted-foreground hover:text-foreground">
            <Info className="size-4" aria-hidden />
            Як це працює і де межі методу
          </summary>
          <div className="mt-2 space-y-1 pb-1 text-muted-foreground">{method}</div>
        </details>
      )}
    </header>
  )
}

export function Section({ title, description, actions, children, id }: { title: string; description?: ReactNode; actions?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="mb-10" aria-labelledby={id}>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id={id} className="text-lg font-semibold">
            {title}
          </h2>
          {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  )
}
