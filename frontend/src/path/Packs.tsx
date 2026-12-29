import { useState } from 'react'
import { InlineError } from '@/components/states'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import type { Pack } from './types'

/** Набори запитань, які додаються до кроків. За категорією набір обрано сам, про ситуацію команда каже сама. */
export function Packs({ kind }: { kind?: Pack['kind'] }) {
  const { id, canTake } = useProject()
  const q = useApi(() => pathApi(id).packs(), [id])
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const all = q.data ?? []
  const shown = all.filter((p) => !kind || p.kind === kind)
  const toggle = (p: Pack) => {
    setError('')
    const on = !p.active
    const ids = all.filter((x) => (x.id === p.id ? on : x.active && !x.auto)).map((x) => x.id)
    pathApi(id).savePacks(ids).then(
      (next) => {
        q.setData(next)
        setNote(on ? `Додано до ${p.steps.length > 1 ? 'кроків' : 'кроку'} ${p.steps.join(' і ')}` : 'Прибрано. Відповіді, які вже є, збережено')
      },
      (e: Error) => setError(e.message),
    )
  }
  if (!shown.length) return null
  return (
    <div className="flex flex-col gap-3">
      {shown.map((p) => (
        <label key={p.id} className="flex min-h-12 cursor-pointer items-center gap-3 has-disabled:cursor-default">
          <input type="checkbox" className="size-5 shrink-0 accent-foreground" checked={p.active} disabled={!canTake || p.auto} onChange={() => toggle(p)} />
          <span>
            {p.title}
            {p.auto && <span className="text-muted-foreground"> · за категорією бренду</span>}
          </span>
        </label>
      ))}
      <p role="status" className="text-muted-foreground">
        {note}
      </p>
      <InlineError message={error} />
    </div>
  )
}
