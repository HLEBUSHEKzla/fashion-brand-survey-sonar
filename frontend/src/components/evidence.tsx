import { Badge } from './ui/badge'
import { cn } from '@/lib/utils'

export type EvidenceLevel = 'hypothesis' | 'signal' | 'confirmed' | 'behavior' | 'unknown'

export const EVIDENCE_LABELS: Record<EvidenceLevel, string> = {
  hypothesis: 'Гіпотеза',
  signal: 'Сигнал',
  confirmed: 'Підтверджено',
  behavior: 'Перевірено поведінкою',
  unknown: 'Рівень не вказано',
}

export const EVIDENCE_HINTS: Record<EvidenceLevel, string> = {
  hypothesis: 'Одне джерело, один респондент або лише дані з інтернету. На пріоритети не впливає.',
  signal: 'Кілька незалежних респондентів одного типу даних.',
  confirmed: 'Тріангуляція: збіг щонайменше двох типів даних або якісних і кількісних результатів.',
  behavior: 'Друга хвиля, лист очікування або передзамовлення показали те саме.',
  unknown: 'Бекенд не повернув рівень доказовості.',
}

/** Нормалізація рівня з будь-якого формату бекенду (рядок, число 1–4, українська назва). */
export function normalizeEvidence(raw: unknown): EvidenceLevel {
  if (typeof raw === 'number') return (['unknown', 'hypothesis', 'signal', 'confirmed', 'behavior'][raw] as EvidenceLevel) ?? 'unknown'
  const s = String(raw ?? '').toLowerCase()
  if (!s) return 'unknown'
  if (/^[1-4]$/.test(s)) return normalizeEvidence(Number(s))
  if (s.includes('behav') || s.includes('поведін') || s.includes('verified')) return 'behavior'
  if (s.includes('confirm') || s.includes('підтвер') || s.includes('triang')) return 'confirmed'
  if (s.includes('hypo') || s.includes('гіпот')) return 'hypothesis'
  if (s.includes('signal') || s.includes('сигнал')) return 'signal'
  return 'unknown'
}

// Чим вищий рівень, тим щільніша позначка: пунктир → рамка → заливка. Кольором не кодуємо: акцент на екрані один.
const styles: Record<EvidenceLevel, string> = {
  hypothesis: 'border-dashed border-input text-muted-foreground',
  signal: 'border-foreground text-foreground',
  confirmed: 'border-foreground bg-foreground text-background',
  behavior: 'border-foreground bg-foreground text-background',
  unknown: 'border-border text-muted-foreground',
}

const dots: Record<EvidenceLevel, number> = { unknown: 0, hypothesis: 1, signal: 2, confirmed: 3, behavior: 4 }

export function EvidenceBadge({ level, className }: { level: unknown; className?: string }) {
  const l = normalizeEvidence(level)
  return (
    <Badge
      variant="outline"
      className={cn(styles[l], className)}
      title={EVIDENCE_HINTS[l]}
      aria-label={`Рівень доказовості: ${EVIDENCE_LABELS[l]} (${dots[l]} з 4). ${EVIDENCE_HINTS[l]}`}
    >
      <span aria-hidden className="flex gap-0.5">
        {[1, 2, 3, 4].map((i) => (
          <span key={i} className={cn('inline-block size-1.5 rounded-sm', i <= dots[l] ? 'bg-current' : 'bg-current opacity-25')} />
        ))}
      </span>
      {EVIDENCE_LABELS[l]}
    </Badge>
  )
}

export type Verdict = 'holds' | 'weakens' | 'fails' | 'unknown'

export function normalizeVerdict(raw: unknown): Verdict {
  const s = String(raw ?? '').toLowerCase()
  if (!s) return 'unknown'
  if (s.includes('not') || s.includes('fail') || s.includes('не трим') || s.includes('reject') || s.includes('refut')) return 'fails'
  if (s.includes('weak') || s.includes('слаб')) return 'weakens'
  if (s.includes('hold') || s.includes('трим') || s.includes('stand') || s.includes('pass')) return 'holds'
  return 'unknown'
}

const verdictMeta: Record<Verdict, { label: string; cls: string }> = {
  holds: { label: 'Тримається', cls: 'border-foreground' },
  weakens: { label: 'Слабшає', cls: 'border-dashed border-foreground' },
  fails: { label: 'Не тримається', cls: 'border-destructive text-destructive' },
  unknown: { label: 'Скептик ще не перевіряв', cls: 'border-border text-muted-foreground' },
}

export function VerdictBadge({ verdict }: { verdict: unknown }) {
  const v = normalizeVerdict(verdict)
  const { label, cls } = verdictMeta[v]
  return (
    <Badge variant="outline" className={cls} aria-label={`Вердикт скептика: ${label}`}>
      {label}
    </Badge>
  )
}

export function FragileBadge() {
  return (
    <Badge variant="outline" className="border-destructive text-destructive" title="Аналіз «без одного»: топ змінюється без одного респондента">
      Крихкий висновок
    </Badge>
  )
}
