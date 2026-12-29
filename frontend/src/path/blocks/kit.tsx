import type { ReactNode } from 'react'
import { useState } from 'react'
import { InlineError, Spinner } from '@/components/states'
import { useApi } from '@/lib/useApi'
import type { ApiState } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import type { Loose } from '@/lib/utils'
import { pathApi } from '../api'
import type { PathApi } from '../api'
import { Trouble } from '../bits'
import type { Topic } from '../types'

export interface BlockProps {
  step: number
  /** Є лише на зустрічі: блок показує те, що стосується теми. */
  topic?: Topic
  /** Рішення вже стоїть поруч, вдруге його не пишемо. */
  short?: boolean
}

/** Робочі екрани влаштовані однаково: узяли дані, показали висновок, після зміни взяли знову. */
export function useBlock<T = Loose>(path: string): { api: PathApi; q: ApiState<T>; take: boolean; id: string } {
  const { id, canTake } = useProject()
  const api = pathApi(id)
  return { api, q: useApi(() => api.get<T>(path), [id, path]), take: canTake, id }
}

export function Loaded<T>({ q, children }: { q: ApiState<T>; children: (d: T) => ReactNode }) {
  if (q.data !== undefined) return <>{children(q.data)}</>
  if (q.error) return <Trouble error={q.error} onRetry={q.reload} />
  return <Spinner />
}

/** Заголовок-висновок усередині блоку. */
export function H({ children }: { children: ReactNode }) {
  return <h2 className="font-serif text-2xl">{children}</h2>
}

export function Quiet({ children }: { children: ReactNode }) {
  return <p className="text-muted-foreground">{children}</p>
}

/** Дія з помилкою під кнопкою. Повертає обробник і рядок для показу. */
export function useDo(after?: () => unknown) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const run = (p: () => Promise<unknown>) => {
    setBusy(true)
    setError('')
    return p()
      .then(() => after?.(), (e: Error) => setError(e.message))
      .finally(() => setBusy(false))
  }
  return { run, busy, error, Err: () => <InlineError message={error} /> }
}

export function Table({ head, rows, caption }: { head: string[]; rows: ReactNode[][]; caption: string }) {
  return (
    <div className="relative overflow-x-auto" tabIndex={0} role="group" aria-label={caption}>
      <table className="w-full border-collapse text-left text-base">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {head.map((h, i) => (
              <th key={i} scope="col" className="border-b-2 border-foreground py-2 pr-6 align-bottom font-bold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, k) =>
                k === 0 ? (
                  <th key={k} scope="row" className="border-b border-border py-3 pr-6 align-top font-normal">
                    {c}
                  </th>
                ) : (
                  <td key={k} className="border-b border-border py-3 pr-6 align-top">
                    {c}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Pick({ label, value, options, onChange, hideLabel, disabled }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void; hideLabel?: boolean; disabled?: boolean }) {
  return (
    <label className="flex flex-col gap-2">
      <span className={hideLabel ? 'sr-only' : 'font-bold'}>{label}</span>
      <select disabled={disabled} className="h-12 w-full cursor-pointer rounded-md border-2 border-dashed border-input bg-background px-3 text-base text-foreground disabled:cursor-default" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([k, t]) => (
          <option key={k} value={k}>
            {t}
          </option>
        ))}
      </select>
    </label>
  )
}

export const names = (o: Record<string, string>) => Object.entries(o)

/** 2026-12-29 → 29.12.2026 */
export const day = (iso: string) => iso.split('-').reverse().join('.')
