import type { SatPoint } from './model'

/** Проста SVG-діаграма кривої насичення: стовпці — нові коди, лінія — частка нової інформації і поріг. */
export function SaturationChart({ points, threshold }: { points: SatPoint[]; threshold?: number }) {
  if (!points.length) return null
  const W = 640
  const H = 240
  const pad = { l: 40, r: 44, t: 16, b: 36 }
  const iw = W - pad.l - pad.r
  const ih = H - pad.t - pad.b
  const maxCodes = Math.max(1, ...points.map((p) => p.newCodes ?? 0))
  const hasInfo = points.some((p) => p.newInfo !== undefined)
  const infoVals = points.map((p) => p.newInfo ?? 0)
  const maxInfo = Math.max(threshold ?? 0, ...infoVals, 0.01)
  const bw = Math.min(36, (iw / points.length) * 0.6)
  const x = (i: number) => pad.l + (iw / points.length) * (i + 0.5)
  const yCodes = (v: number) => pad.t + ih - (v / maxCodes) * ih
  const yInfo = (v: number) => pad.t + ih - (v / maxInfo) * ih
  const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i)},${yInfo(p.newInfo ?? 0)}`).join(' ')
  const desc = points.map((p) => `${p.label}: ${p.newCodes ?? '—'} нових кодів${p.newInfo !== undefined ? `, ${(p.newInfo * 100).toFixed(1)}% нової інформації` : ''}`).join('; ')

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Крива насичення. ${desc}`}>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line x1={pad.l} x2={W - pad.r} y1={pad.t + ih * (1 - f)} y2={pad.t + ih * (1 - f)} className="stroke-border" strokeWidth={1} />
            <text x={pad.l - 6} y={pad.t + ih * (1 - f) + 4} textAnchor="end" className="fill-muted-foreground text-[12px]">
              {Number.isInteger(maxCodes * f) ? maxCodes * f : ''}
            </text>
            {hasInfo && (
              <text x={W - pad.r + 6} y={pad.t + ih * (1 - f) + 4} className="fill-muted-foreground text-[12px]">
                {(maxInfo * f * 100).toFixed(0)}%
              </text>
            )}
          </g>
        ))}
        {points.map((p, i) => (
          <g key={i}>
            <rect x={x(i) - bw / 2} y={yCodes(p.newCodes ?? 0)} width={bw} height={pad.t + ih - yCodes(p.newCodes ?? 0)} rx={6} className="fill-primary/40" />
            <text x={x(i)} y={H - pad.b + 16} textAnchor="middle" className="fill-muted-foreground text-[12px]">
              {p.label}
            </text>
          </g>
        ))}
        {hasInfo && <path d={line} fill="none" className="stroke-primary" strokeWidth={2} />}
        {hasInfo && points.map((p, i) => <circle key={i} cx={x(i)} cy={yInfo(p.newInfo ?? 0)} r={3} className="fill-primary" />)}
        {threshold !== undefined && hasInfo && (
          <g>
            <line x1={pad.l} x2={W - pad.r} y1={yInfo(threshold)} y2={yInfo(threshold)} className="stroke-destructive" strokeDasharray="4 4" strokeWidth={1.5} />
            <text x={pad.l + 4} y={yInfo(threshold) - 4} className="fill-destructive text-[12px]">
              поріг {(threshold * 100).toFixed(0)}%
            </text>
          </g>
        )}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-4 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-3 rounded-sm bg-primary/25" aria-hidden /> нові коди (ліва вісь)
        </span>
        {hasInfo && (
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4 bg-primary" aria-hidden /> частка нової інформації (права вісь)
          </span>
        )}
      </figcaption>
    </figure>
  )
}
