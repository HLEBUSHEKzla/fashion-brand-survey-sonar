import { useState } from 'react'
import { api } from '@/lib/api'
import { num, pick, type Loose } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { InlineError } from '@/components/states'

const FIELDS: { key: string; label: string; suffix: string }[] = [
  { key: 'price', label: 'Ціна для покупця', suffix: '₴' },
  { key: 'unit_cost', label: 'Собівартість одиниці', suffix: '₴' },
  { key: 'conversion_pct', label: 'Конверсія відвідувачів', suffix: '%' },
  { key: 'ads_pct', label: 'Реклама від ціни', suffix: '%' },
  { key: 'ops_pct', label: 'Логістика й операції від ціни', suffix: '%' },
  { key: 'batch', label: 'Партія', suffix: 'шт.' },
]
const COMPUTED: { key: string; label: string; fmt: (v: number) => string }[] = [
  { key: 'unit_margin', label: 'Маржа з одиниці', fmt: (v) => `${v.toFixed(0)} ₴` },
  { key: 'margin_pct', label: 'Маржинальність', fmt: (v) => `${(v <= 1 ? v * 100 : v).toFixed(0)}%` },
  { key: 'revenue_per_1000', label: 'Виручка на 1000 відвідувачів', fmt: (v) => `${v.toFixed(0)} ₴` },
  { key: 'profit_per_1000', label: 'Прибуток на 1000 відвідувачів', fmt: (v) => `${v.toFixed(0)} ₴` },
  { key: 'batch_cost', label: 'Вартість партії', fmt: (v) => `${v.toFixed(0)} ₴` },
  { key: 'break_even_units', label: 'Точка беззбитковості', fmt: (v) => `${Math.ceil(v)} шт.` },
]

/** Бізнес-картка альтернативи: введення припущень команди і розрахунок на сервері. */
export function BusinessCard({ projectId, altKey, card, canEdit, onSaved }: { projectId: string; altKey: string; card: Loose | undefined; canEdit: boolean; onSaved: () => void }) {
  const [vals, setVals] = useState<Record<string, string>>(() => Object.fromEntries(FIELDS.map((f) => [f.key, num(card, f.key) !== undefined ? String(num(card, f.key)) : ''])))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const computed = (pick<Loose>(card, 'computed') ?? {}) as Loose
  async function save() {
    setPending(true)
    setError(undefined)
    try {
      const body: Record<string, number> = {}
      for (const f of FIELDS) {
        const v = Number(vals[f.key].replace(',', '.'))
        if (!Number.isFinite(v) || vals[f.key] === '') throw new Error(`Заповніть «${f.label}»`)
        body[f.key] = v
      }
      await api.putBusiness(projectId, altKey, body)
      onSaved()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  const hasComputed = Object.keys(computed).length > 0
  return (
    <div>
      <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Бізнес-картка</h4>
      <p className="mb-2 text-xs text-muted-foreground">Цифри — припущення команди, не результат дослідження. Розрахунок показує, за яких умов варіант сходиться економічно.</p>
      <div className="grid grid-cols-2 gap-2">
        {FIELDS.map((f) => (
          <label key={f.key} className="flex flex-col gap-1 text-xs">
            <span className="text-muted-foreground">
              {f.label}, {f.suffix}
            </span>
            <Input inputMode="decimal" value={vals[f.key]} disabled={!canEdit} onChange={(e) => setVals((v) => ({ ...v, [f.key]: e.target.value }))} className="h-8" />
          </label>
        ))}
      </div>
      {canEdit && (
        <Button size="sm" variant="outline" className="mt-2" onClick={save} disabled={pending}>
          {pending ? 'Рахуємо…' : 'Порахувати'}
        </Button>
      )}
      <InlineError message={error} />
      {hasComputed && (
        <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
          {COMPUTED.filter((c) => num(computed, c.key) !== undefined).map((c) => (
            <div key={c.key} className="contents">
              <dt className="text-muted-foreground">{c.label}</dt>
              <dd className={`text-right tabular-nums ${c.key === 'profit_per_1000' && (num(computed, c.key) ?? 0) < 0 ? 'text-destructive' : ''}`}>{c.fmt(num(computed, c.key) ?? 0)}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}
