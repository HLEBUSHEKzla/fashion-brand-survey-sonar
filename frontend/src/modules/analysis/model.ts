import { arr, list, num, pick, str, textOf, type Loose } from '@/lib/utils'

export interface Signal {
  id: string
  /** Числовий id у базі — для PATCH /signals/{id}/review і POST /signals/{id}/behavior */
  dbId?: number
  title: string
  description?: string
  level: unknown
  reasons: string[]
  quotesFor: unknown[]
  quotesAgainst: unknown[]
  respondents?: number
  mentions?: number
  fragile: boolean
  robustnessNote?: string
  verdict: unknown
  verdictNote?: string
  unknowns: string[]
  priority?: number
  formula?: string
  theme?: string
  segments: string[]
  sourceTypes: string[]
  reactions: { label: string; consequence?: string }[]
  verification: { question: string; answer: string }[]
  altExplanations: string[]
  counterShare?: number
  topicModelSupport?: boolean
  topRespondent?: string
  topShare?: number
  survivesEachRemoval?: boolean
  topKFragile?: boolean
  share?: { k?: number; n?: number; value?: number; low?: number; high?: number }
  weakEvidence?: number
  wave2?: Loose
  behavior?: Loose
  counterCheck?: { searched?: boolean; fragments?: number; respondents?: number; found?: number }
  sensitivity?: Loose
  top?: { k?: number; frequency?: number }
  jtbd?: string
  kanoPrelim?: string
  brandFit?: { verdict?: string; reason?: string }
  quadrant?: string
  review?: Loose
  confidence?: { label?: string; concerns: { component: string; serious: boolean; reason: string }[] }
  agreed?: number
  noiseFloor?: number
  next?: { key?: string; p?: number; distinct?: boolean }
  raw: Loose
}

function obj(v: unknown): Loose | undefined {
  return v && typeof v === 'object' && !Array.isArray(v) ? (v as Loose) : undefined
}

function strings(v: unknown): string[] {
  if (v === undefined || v === null) return []
  if (typeof v === 'string') return v.trim() ? [v] : []
  if (Array.isArray(v)) return v.map(textOf).filter(Boolean)
  return [textOf(v)].filter(Boolean)
}

export function normalizeSignal(s: Loose, i: number): Signal {
  const skeptic = pick<Loose | string>(s, 'skeptic', 'skeptic_review')
  const fr = pick<Loose>(s, 'fragility', 'robustness', 'loo', 'leave_one_out')
  const frObj = fr && typeof fr === 'object' ? fr : undefined
  const topK = pick<unknown>(s, 'top_k_fragile') === true
  const fragile = pick<unknown>(s, 'fragile', 'is_fragile') === true || (frObj ? pick(frObj, 'fragile') === true : false) || topK
  const frReasons = frObj ? strings(pick(frObj, 'reasons')) : []
  const respondentsRaw = pick<unknown>(s, 'n_respondents', 'respondents', 'respondent_count', 'support')
  const nmf = pick<unknown>(s, 'nmf_supported')
  return {
    id: str(s, 'key', 'id', 'code') ?? `s${i}`,
    dbId: typeof s.id === 'number' ? (s.id as number) : undefined,
    title: str(s, 'title', 'name', 'statement', 'label') ?? `Сигнал ${i + 1}`,
    description: str(s, 'claim', 'description', 'summary', 'text'),
    level: pick(s, 'level', 'evidence_level'),
    reasons: strings(pick(s, 'reasons', 'level_reasons', 'rationale')),
    quotesFor: arr(s, 'evidence', 'quotes_for', 'supporting', 'quotes'),
    quotesAgainst: arr(s, 'counter_evidence', 'quotes_against', 'contradicting'),
    respondents: Array.isArray(respondentsRaw) ? respondentsRaw.length : num(s, 'n_respondents', 'respondents', 'respondent_count', 'support'),
    mentions: num(s, 'mentions', 'n_mentions'),
    fragile,
    robustnessNote: frReasons.join(' ') || (typeof fr === 'string' ? fr : undefined),
    verdict: typeof skeptic === 'string' ? skeptic : skeptic ? pick(skeptic, 'verdict') : pick(s, 'skeptic_verdict', 'verdict'),
    verdictNote: typeof skeptic === 'object' && skeptic ? str(skeptic, 'summary', 'comment', 'note', 'reason') : undefined,
    unknowns: strings(pick(s, 'unknowns', 'unknown', 'open_questions')),
    priority: num(s, 'priority', 'score', 'opportunity'),
    formula: str(s, 'formula', 'priority_formula'),
    theme: str(s, 'theme_key', 'theme', 'theme_name'),
    segments: strings(pick(s, 'segments', 'segment')),
    sourceTypes: strings(pick(s, 'source_types', 'sources')),
    reactions: arr<unknown>(s, 'reactions', 'possible_reactions').map((r) =>
      typeof r === 'string' ? { label: r } : { label: str(r, 'label', 'title', 'action', 'text') ?? textOf(r), consequence: str(r, 'consequence', 'consequences', 'effect') },
    ),
    verification: typeof skeptic === 'object' && skeptic ? arr<Loose>(skeptic, 'verification').map((v) => ({ question: str(v, 'question') ?? '', answer: str(v, 'answer') ?? '' })) : [],
    altExplanations: typeof skeptic === 'object' && skeptic ? strings(pick(skeptic, 'alternative_explanations')) : [],
    counterShare: num(s, 'counter_share'),
    topicModelSupport: typeof nmf === 'boolean' ? nmf : undefined,
    topRespondent: frObj ? str(frObj, 'top_respondent') : undefined,
    topShare: frObj ? num(frObj, 'top_share') : undefined,
    survivesEachRemoval: frObj && typeof pick(frObj, 'survives_each_removal') === 'boolean' ? (pick(frObj, 'survives_each_removal') as boolean) : undefined,
    topKFragile: topK,
    share: (() => {
      const o = obj(pick(s, 'share'))
      return o ? { k: num(o, 'k'), n: num(o, 'n'), value: num(o, 'value'), low: num(o, 'low'), high: num(o, 'high') } : undefined
    })(),
    weakEvidence: num(s, 'weak_evidence'),
    wave2: obj(pick(s, 'wave2')),
    behavior: obj(pick(s, 'behavior')),
    counterCheck: (() => {
      const o = obj(pick(s, 'counter_check'))
      return o ? { searched: typeof o.searched === 'boolean' ? (o.searched as boolean) : undefined, fragments: num(o, 'fragments'), respondents: num(o, 'respondents'), found: num(o, 'found') } : undefined
    })(),
    sensitivity: obj(pick(s, 'sensitivity')),
    top: (() => {
      const o = obj(pick(s, 'top'))
      return o ? { k: num(o, 'k'), frequency: num(o, 'frequency') } : undefined
    })(),
    jtbd: str(s, 'jtbd') ?? (obj(pick(s, 'jtbd')) ? textOf(pick(s, 'jtbd')) : undefined),
    kanoPrelim: str(s, 'kano_prelim'),
    brandFit: (() => {
      const o = obj(pick(s, 'brand_fit'))
      return o ? { verdict: str(o, 'verdict'), reason: str(o, 'reason') } : undefined
    })(),
    quadrant: str(s, 'quadrant'),
    review: obj(pick(s, 'review')),
    confidence: (() => {
      const o = obj(pick(s, 'confidence'))
      return o
        ? { label: str(o, 'label'), concerns: arr<Loose>(o, 'concerns').map((c) => ({ component: str(c, 'component') ?? '', serious: pick(c, 'serious') === true, reason: str(c, 'reason') ?? '' })) }
        : undefined
    })(),
    agreed: num(s, 'agreed'),
    noiseFloor: num(s, 'noise_floor'),
    next: (() => {
      const o = obj(pick(s, 'next'))
      return o ? { key: str(o, 'key'), p: num(o, 'p'), distinct: typeof o.distinct === 'boolean' ? (o.distinct as boolean) : undefined } : undefined
    })(),
    raw: s,
  }
}

export interface Hypothesis {
  id: string
  text: string
  status: string
  signalKeys: string[]
  explanation?: string
  quotesFor: unknown[]
  quotesAgainst: unknown[]
  checks: Loose[]
  notCountable?: string
}

export function normalizeHypotheses(data: unknown): Hypothesis[] {
  return arr<Loose>(data, 'hypotheses').map((h, i) => ({
    id: str(h, 'id', 'key') ?? `H${i + 1}`,
    text: str(h, 'text', 'statement') ?? '',
    status: (str(h, 'status', 'verdict') ?? '').toLowerCase(),
    signalKeys: arr<unknown>(h, 'signal_keys', 'signals').map(textOf),
    explanation: str(h, 'explanation', 'note'),
    quotesFor: arr(h, 'for', 'evidence'),
    quotesAgainst: arr(h, 'against', 'counter_evidence'),
    checks: arr<Loose>(h.numbers, 'checks'),
    notCountable: str(h.numbers, 'not_countable'),
  }))
}

export function normalizeSignals(data: unknown): Signal[] {
  return list<Loose>(data, 'signals').map(normalizeSignal)
}

export interface Theme {
  id: string
  name: string
  description?: string
  level: unknown
  evidence: unknown[]
  counter: unknown[]
  counterIds: string[]
  counterNote?: string
  unknowns?: string
  respondents?: number
  modelSupport?: boolean
  modelOverlap?: number
  modelWords: string[]
  modelThreshold?: number
  codes: string[]
  opposing: string[]
}

export function normalizeThemes(data: unknown): Theme[] {
  return list<Loose>(data, 'themes').map((t, i) => {
    const nmf = pick<Loose>(t, 'nmf', 'topic_model')
    const support = nmf && typeof nmf === 'object' ? pick<unknown>(nmf, 'supported') : pick<unknown>(t, 'topic_model_support', 'model_support', 'supported_by_topic_model')
    return {
      id: str(t, 'key', 'id') ?? `t${i}`,
      name: str(t, 'name', 'title', 'label') ?? `Тема ${i + 1}`,
      description: str(t, 'claim', 'description', 'summary'),
      level: pick(t, 'evidence_level', 'level'),
      evidence: arr(t, 'evidence', 'quotes', 'supporting'),
      counter: arr(t, 'counter_evidence', 'quotes_against'),
      counterIds: arr<unknown>(t, 'counter_fragment_ids').map(textOf).filter(Boolean),
      counterNote: str(t, 'counter_note'),
      unknowns: str(t, 'unknowns'),
      respondents: num(t, 'n_respondents', 'respondents'),
      modelSupport: typeof support === 'boolean' ? support : undefined,
      modelOverlap: nmf && typeof nmf === 'object' ? num(nmf, 'overlap') : undefined,
      modelWords: nmf && typeof nmf === 'object' ? arr<unknown>(nmf, 'words').map(textOf) : [],
      codes: arr<unknown>(t, 'code_ids', 'codes').map(textOf).filter(Boolean),
      opposing: arr<unknown>(t, 'opposing_code_ids').map(textOf).filter(Boolean),
      modelThreshold: nmf && typeof nmf === 'object' ? num(nmf, 'threshold') : undefined,
    }
  })
}

export interface SatPoint {
  x: number
  label: string
  newCodes?: number
  newInfo?: number
}

export function normalizeSaturation(data: unknown): { points: SatPoint[]; threshold?: number; reachedAt?: string; reached?: boolean; summary?: string; caveat?: string; perInterview: { label: string; n: number }[] } {
  const d = (data ?? {}) as Loose
  const steps = arr<Loose>(d, 'steps', 'curve', 'points')
  let points: SatPoint[] = steps.map((s, i) => ({
    x: num(s, 'run_end', 'interview', 'n', 'x') ?? i + 1,
    label: str(s, 'label') ?? String(num(s, 'run_end', 'interview', 'n') ?? i + 1),
    newCodes: num(s, 'new_codes', 'new'),
    newInfo: num(s, 'new_info', 'share', 'y'),
  }))
  if (points.length === 0) {
    const per = arr<number>(d, 'new_per_interview', 'new_codes_per_interview')
    points = per.map((v, i) => ({ x: i + 1, label: String(i + 1), newCodes: typeof v === 'number' ? v : Number(v) }))
  }
  const sat = pick<Loose>(d, 'saturation', 'reached_at')
  return {
    points,
    threshold: num(d, 'threshold', 'new_info_max') ?? 0.05,
    reachedAt: sat && typeof sat === 'object' ? (str(sat, 'label') ?? str(sat, 'run_end')) : sat !== undefined ? String(sat) : undefined,
    reached: typeof pick(d, 'reached') === 'boolean' ? (pick(d, 'reached') as boolean) : undefined,
    summary: str(d, 'summary', 'conclusion'),
    caveat: str(d, 'caveat', 'note'),
    perInterview: arr<unknown>(d, 'new_per_interview').map((n, i) => ({ label: textOf(arr<unknown>(d, 'order')[i]) || String(i + 1), n: Number(n) || 0 })),
  }
}
