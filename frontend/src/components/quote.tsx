import { Link, useParams } from 'react-router-dom'
import { str, textOf, type Loose } from '@/lib/utils'
import { cn } from '@/lib/utils'

/** Ідентифікатор фрагмента з будь-якого формату доказу. */
export function fragmentId(q: unknown): string | undefined {
  if (typeof q === 'string' || typeof q === 'number') return undefined
  return str(q, 'fragment', 'fragment_id', 'fragment_code', 'ref')
}

/** Посилання на фрагмент: відкриває екран «Дані» з пошуком за кодом фрагмента. */
export function FragmentLink({ id, className }: { id: string; className?: string }) {
  const { projectId } = useParams()
  return (
    <Link
      to={`/projects/${projectId}/data?fragment=${encodeURIComponent(id)}`}
      className={cn('font-mono text-xs text-primary underline-offset-2 hover:underline', className)}
      aria-label={`Відкрити фрагмент ${id}`}
    >
      [{id}]
    </Link>
  )
}

export function Quote({ q, tone = 'for' }: { q: unknown; tone?: 'for' | 'against' | 'neutral' }) {
  const o = (typeof q === 'object' && q ? q : {}) as Loose
  const text = typeof q === 'string' ? q : str(o, 'quote', 'text', 'excerpt', 'content') ?? textOf(q)
  const id = fragmentId(q)
  const who = str(o, 'respondent', 'respondent_code', 'respondent_id', 'speaker')
  const src = str(o, 'source_type', 'source')
  const verified = o.verified
  const code = str(o, 'code_id', 'code_name')
  const weak = str(o, 'weak')
  return (
    <figure
      className={cn(
        'border-l-2 py-1 pl-3 text-sm',
        tone === 'for' && 'border-[var(--ev-behavior-fg)]/60',
        tone === 'against' && 'border-destructive/60',
        tone === 'neutral' && 'border-border',
      )}
    >
      <blockquote className={cn('font-serif italic leading-relaxed', weak && 'text-muted-foreground')}>«{text}»</blockquote>
      {weak && (
        <p className="mt-1 text-xs text-[var(--ev-signal-fg)]" title={weak}>
          відповідь на навідне питання, у рівень доказовості не враховано
        </p>
      )}
      {(id || who || src || code || typeof verified === 'boolean') && (
        <figcaption className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {id && <FragmentLink id={id} />}
          {who && <span>респондент {who}</span>}
          {src && <span>· {sourceTypeLabel(src)}</span>}
          {code && <span className="font-mono">· {code}</span>}
          {verified === true && <span title="Цитату знайдено дослівно в тексті джерела">· ✓ дослівно в джерелі</span>}
          {verified === false && <span className="text-destructive">· цитату не знайдено в джерелі</span>}
        </figcaption>
      )}
    </figure>
  )
}

export function sourceTypeLabel(s: string | undefined): string {
  if (!s) return '—'
  const k = s.toLowerCase()
  if (k.includes('form') || k.includes('survey') || k.includes('csv') || k.includes('sheet')) return 'форма'
  if (k.includes('transcript') || k.includes('audio') || k.includes('аудіо')) return 'розшифровка аудіо'
  if (k.includes('interview') || k.includes('інтерв')) return 'інтерв’ю'
  if (k.includes('web') || k.includes('internet')) return 'інтернет'
  return s
}
