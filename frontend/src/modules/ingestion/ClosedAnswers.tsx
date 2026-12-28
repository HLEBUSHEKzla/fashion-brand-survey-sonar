import { useState } from 'react'
import { api, type Id } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { arr, num, plural, str, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { DataState } from '@/components/states'

const share = (v?: number) => (v === undefined ? '—' : `${Math.round(v * 100)}%`)

/** Розподіл відповідей на закриті питання. Смуга — частка, тонка лінія — 95% інтервал. */
export function ClosedAnswers({ projectId, refreshKey }: { projectId: Id; refreshKey?: unknown }) {
  const r = useApi(() => api.closedAnswers(projectId), [projectId, refreshKey])
  const questions = arr<Loose>(r.data, 'questions')
  const excluded = arr<Loose>(r.data, 'excluded')
  const psm = r.data?.psm as Loose | null | undefined
  const n = num(r.data, 'n') ?? 0
  if (!r.loading && !r.error && questions.length === 0) return null
  return (
    <Section
      title="Закриті питання анкети"
      id="closed-h"
      description="Рахує код, без моделі. Частки стосуються цих анкет, а не ринку: лінія показує 95% інтервал Вілсона."
    >
      <DataState loading={r.loading} error={r.error} empty={false} onRetry={r.reload}>
        <p className="mb-4 text-sm text-muted-foreground">
          У підрахунку {n} {plural(n, 'анкета', 'анкети', 'анкет')}.
          {excluded.length > 0 && ` Не враховано: ${excluded.map((e) => `${str(e, 'code')} (${str(e, 'reason')})`).join(', ')}.`}
        </p>
        <div className="grid gap-x-10 gap-y-8 md:grid-cols-2">
          {questions.map((q) => (
            <div key={str(q, 'id')}>
              <p className="text-sm font-medium">
                <span className="mr-2 font-mono text-xs text-muted-foreground">{str(q, 'id')}</span>
                {str(q, 'text')}
              </p>
              <p className="mb-2 text-xs text-muted-foreground">
                Відповіли: {num(q, 'n')}
                {num(q, 'mean') !== undefined && ` · середнє ${num(q, 'mean')?.toFixed(1)} · медіана ${num(q, 'median')}`}
              </p>
              <ul className="flex flex-col gap-1.5">
                {arr<Loose>(q, 'options')
                  .filter((o) => (num(o, 'k') ?? 0) > 0)
                  .map((o) => (
                    <li key={str(o, 'option')} className="text-xs">
                      <div className="flex justify-between gap-3">
                        <span>{str(o, 'option')}</span>
                        <span className="shrink-0 text-muted-foreground">
                          {num(o, 'k')} · {share(num(o, 'share'))} [{share(num(o, 'low'))}–{share(num(o, 'high'))}]
                        </span>
                      </div>
                      <div className="relative mt-1 h-1.5 rounded-full bg-muted" aria-hidden>
                        <div className="h-full rounded-full bg-primary" style={{ width: share(num(o, 'share')) }} />
                        <div
                          className="absolute top-1/2 h-px bg-foreground"
                          style={{ left: share(num(o, 'low')), width: `${((num(o, 'high') ?? 0) - (num(o, 'low') ?? 0)) * 100}%` }}
                        />
                      </div>
                    </li>
                  ))}
              </ul>
            </div>
          ))}
        </div>
        <Contrasts projectId={projectId} refreshKey={refreshKey} />
        {psm && num(psm, 'opp') !== undefined && (
          <p className="mt-6 text-sm">
            Ціна за Van Westendorp ({num(psm, 'n')} {plural(num(psm, 'n') ?? 0, 'анкета', 'анкети', 'анкет')}): прийнятний діапазон {num(psm, 'pmc')?.toFixed(0) ?? '—'}–
            {num(psm, 'pme')?.toFixed(0) ?? '—'} грн, оптимальна ціна {num(psm, 'opp')?.toFixed(0)} грн.
            {(num(psm, 'skipped') ?? 0) > 0 && ` Відкинуто через суперечливі ціни: ${num(psm, 'skipped')}.`}
          </p>
        )}
      </DataState>
    </Section>
  )
}

/** Чим одна група відрізняється від решти. За замовчуванням розріз, який команда заклала в план. */
function Contrasts({ projectId, refreshKey }: { projectId: Id; refreshKey?: unknown }) {
  const [by, setBy] = useState('')
  const r = useApi(() => api.contrasts(projectId, by || undefined), [projectId, by, refreshKey])
  const options = arr<Loose>(r.data, 'by')
  const rows = arr<Loose>(r.data, 'differences')
  const split = str(r.data, 'split')
  const planned = str(r.data, 'planned')
  if (!r.data || options.length === 0) return null
  return (
    <div className="mt-8 border-t border-border pt-6">
      <h3 className="font-serif text-xl italic">Хто відповідає інакше</h3>
      <p className="mt-1 mb-3 max-w-3xl text-sm text-muted-foreground">
        Кожен варіант порівнюється між групою і рештою анкет точним тестом Фішера, з поправкою на кількість порівнянь. Різниця на малій вибірці — підстава
        перевірити в другій хвилі, а не доказ.
      </p>
      <label className="flex flex-col gap-1 text-sm">
        Розділити анкети за питанням
        <select className="h-10 max-w-xl rounded-full border border-border bg-background px-4" value={by || split || ''} onChange={(e) => setBy(e.target.value)}>
          {!split && <option value="">оберіть питання</option>}
          {options.map((o) => (
            <option key={str(o, 'id')} value={str(o, 'id')}>
              {str(o, 'id')} {str(o, 'text')}
              {str(o, 'id') === planned ? ' (з плану)' : ''}
            </option>
          ))}
        </select>
      </label>
      {split && (
        <>
          {planned && split !== planned && (
            <p className="mt-2 text-xs text-muted-foreground">Цього розрізу немає в критеріях гіпотез, він обраний уже після збору даних. Довіряти йому варто менше.</p>
          )}
          <p className="mt-3 text-xs text-muted-foreground">Порівнянь: {num(r.data, 'tested')}. Витримали поправку: {rows.length}.</p>
          <ul className="mt-2 flex flex-col divide-y divide-border border-y border-border">
            {rows.map((d, i) => (
              <li key={i} className="py-2 text-sm">
                <span className="font-mono text-xs text-muted-foreground">{str(d, 'question')}</span> «{str(d, 'option')}»: <strong>{num(d, 'k')} з {num(d, 'n')}</strong> у групі «
                {str(d, 'group')}», {num(d, 'rest_k')} з {num(d, 'rest_n')} серед решти
                <span className="text-xs text-muted-foreground"> · q = {num(d, 'q')?.toFixed(3)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
