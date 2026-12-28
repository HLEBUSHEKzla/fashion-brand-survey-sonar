import { arr, type Loose } from '@/lib/utils'

const SERIES: { key: string; label: string; dash?: string; cls: string }[] = [
  { key: 'too_cheap', label: 'занадто дешево', cls: 'stroke-muted-foreground', dash: '4 3' },
  { key: 'cheap', label: 'дешево', cls: 'stroke-muted-foreground' },
  { key: 'expensive', label: 'дорого', cls: 'stroke-primary' },
  { key: 'too_expensive', label: 'занадто дорого', cls: 'stroke-primary', dash: '4 3' },
]

/** Чотири кумулятивні криві Van Westendorp із позначками PMC, OPP, IPP, PME. */
export function PriceChart({ curves, marks }: { curves: Loose; marks: Record<string, number | undefined> }) {
  const prices = arr<number>(curves, 'prices')
  if (prices.length < 2) return null
  const W = 640
  const H = 260
  const pad = { l: 40, r: 16, t: 20, b: 36 }
  const iw = W - pad.l - pad.r
  const ih = H - pad.t - pad.b
  const minP = Math.min(...prices)
  const maxP = Math.max(...prices)
  const x = (p: number) => pad.l + ((p - minP) / (maxP - minP || 1)) * iw
  const y = (v: number) => pad.t + ih - v * ih
  const ticks = 5
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Криві Van Westendorp. PMC ${marks.pmc ?? '—'}, OPP ${marks.opp ?? '—'}, IPP ${marks.ipp ?? '—'}, PME ${marks.pme ?? '—'} грн.`}>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line x1={pad.l} x2={W - pad.r} y1={y(f)} y2={y(f)} className="stroke-border" />
            <text x={pad.l - 6} y={y(f) + 4} textAnchor="end" className="fill-muted-foreground text-[12px]">
              {f * 100}%
            </text>
          </g>
        ))}
        {Array.from({ length: ticks + 1 }, (_, i) => minP + ((maxP - minP) * i) / ticks).map((p) => (
          <text key={p} x={x(p)} y={H - pad.b + 16} textAnchor="middle" className="fill-muted-foreground text-[12px]">
            {Math.round(p)}
          </text>
        ))}
        {Object.entries(marks).map(([k, v]) =>
          v === undefined ? null : (
            <g key={k}>
              <line x1={x(v)} x2={x(v)} y1={pad.t} y2={pad.t + ih} className="stroke-[var(--ev-signal-fg)]" strokeDasharray="2 3" />
              <text x={x(v)} y={pad.t - 6} textAnchor="middle" className="fill-[var(--ev-signal-fg)] text-[12px] uppercase">
                {k}
              </text>
            </g>
          ),
        )}
        {SERIES.map((s) => {
          const vals = arr<number>(curves, s.key)
          if (vals.length !== prices.length) return null
          const d = prices.map((p, i) => `${i ? 'L' : 'M'}${x(p)},${y(vals[i])}`).join(' ')
          return <path key={s.key} d={d} fill="none" className={s.cls} strokeWidth={2} strokeDasharray={s.dash} />
        })}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-4 text-xs text-muted-foreground">
        {SERIES.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <svg width="20" height="6" aria-hidden>
              <line x1="0" x2="20" y1="3" y2="3" className={s.cls} strokeWidth={2} strokeDasharray={s.dash} />
            </svg>
            {s.label}
          </span>
        ))}
        <span>ціна, грн</span>
      </figcaption>
    </figure>
  )
}
