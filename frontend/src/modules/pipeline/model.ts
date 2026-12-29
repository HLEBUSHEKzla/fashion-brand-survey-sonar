import { arr, pick, str, type Loose } from '@/lib/utils'

export type StageStatus = 'pending' | 'running' | 'done' | 'failed' | 'waiting' | 'skipped'

export interface Stage {
  key: string
  label: string
  status: StageStatus
  rawStatus?: string
  detail?: string
  error?: string
  startedAt?: string
  finishedAt?: string
  gate?: string
  result?: unknown
}

export interface GateOption {
  value: string
  label: string
}

export interface Gate {
  gate: string
  title: string
  question?: string
  options: GateOption[]
  context?: Loose
}

export interface PipelineState {
  stages: Stage[]
  running: boolean
  gate?: Gate
  status?: string
  message?: string
}

export const STAGE_LABELS: Record<string, string> = {
  audit: 'Аудит плану',
  ingest: 'Дані й знеособлення',
  ingestion: 'Прийом і фрагменти',
  codebook: 'Кодбук',
  coding: 'Кодування і перевірка цитат',
  reliability: 'Надійність кодування',
  themes: 'Теми',
  insights: 'Глибинний шар',
  signals: 'Сигнали і пріоритети',
  skeptic: 'Перевірка скептиком',
  alternatives: 'Три альтернативи',
  wave2: 'Друга хвиля',
}

export const DEFAULT_ORDER = ['audit', 'ingest', 'codebook', 'coding', 'reliability', 'themes', 'insights', 'skeptic', 'alternatives', 'wave2']

export const STATUS_LABELS: Record<StageStatus, string> = {
  pending: 'очікує',
  running: 'виконується',
  done: 'готово',
  failed: 'помилка',
  waiting: 'чекає рішення людини',
  skipped: 'пропущено',
}

export function normalizeStatus(s: unknown): StageStatus {
  const k = String(s ?? '').toLowerCase()
  if (!k) return 'pending'
  if (/(run|progress|active|started|queued|processing)/.test(k)) return 'running'
  if (/(done|complete|success|finished|ok|approved|passed)/.test(k)) return 'done'
  if (/(fail|error)/.test(k)) return 'failed'
  if (/(wait|await|gate|decision|blocked|paused|review)/.test(k)) return 'waiting'
  if (/skip/.test(k)) return 'skipped'
  return 'pending'
}

export const GATE_META: Record<string, { title: string; question: string; options: GateOption[] }> = {
  plan: {
    title: 'Правки плану після аудиту',
    question: 'Прийняти план із правками аудиту чи доопрацювати його?',
    options: [
      { value: 'approve', label: 'Затвердити' },
      { value: 'stop', label: 'Зупинити' },
    ],
  },
  data: {
    title: 'Перевірка даних',
    question: 'Перевір ролі дикторів і знеособлення на екрані «Дані». Чи можна передавати дані моделі?',
    options: [
      { value: 'approve', label: 'Затвердити' },
      { value: 'stop', label: 'Зупинити' },
    ],
  },
  codebook: {
    title: 'Затвердження кодбука',
    question: 'Переглянь кодбук на екрані «Кодбук». Затвердити поточну версію?',
    options: [
      { value: 'approve', label: 'Затвердити' },
      { value: 'rebuild', label: 'Перебудувати' },
    ],
  },
  signals: {
    title: 'Прийняття сигналів',
    question: 'Переглянь сигнали, контраргументи скептика і крихкі висновки. Прийняти набір сигналів для синтезу альтернатив?',
    options: [
      { value: 'approve', label: 'Затвердити' },
      { value: 'stop', label: 'Зупинити' },
    ],
  },
  alternative: {
    title: 'Вибір альтернативи для перевірки',
    question: 'Обери альтернативу позиціонування, яку перевірить друга хвиля, або всі три.',
    options: [],
  },
}

/** Людям-зрозумілі підписи для значень choice з бекенду. */
export const CHOICE_LABELS: Record<string, string> = {
  approve: 'Затвердити',
  approved: 'Затвердити',
  accept: 'Прийняти',
  stop: 'Зупинити',
  rebuild: 'Перебудувати',
  revise: 'Доопрацювати',
  reject: 'Відхилити',
  all: 'Усі три',
}

export function choiceLabel(choice: string | undefined, gate?: string): string {
  if (!choice) return '—'
  if (CHOICE_LABELS[choice]) return CHOICE_LABELS[choice]
  if (gate && gateKind(gate) === 'alternative' && /^[A-Z]$/.test(choice)) return `Альтернатива ${choice}`
  return choice
}

export function gateKind(gate: string): keyof typeof GATE_META | undefined {
  const g = gate.toLowerCase()
  if (g.includes('alternativ')) return 'alternative'
  if (g.includes('signal') || g.includes('theme')) return 'signals'
  if (g.includes('codebook')) return 'codebook'
  if (g === 'data' || g.includes('ingest')) return 'data'
  if (g.includes('plan') || g.includes('audit')) return 'plan'
  return undefined
}

function normalizeOptions(raw: unknown): GateOption[] {
  return arr<unknown>(raw).map((o) => {
    if (typeof o === 'string') return { value: o, label: CHOICE_LABELS[o] ?? o }
    const value = str(o, 'value', 'id', 'key', 'choice') ?? ''
    return { value, label: str(o, 'label', 'title', 'name') ?? value }
  }).filter((o) => o.value)
}

export function normalizePipeline(raw: unknown): PipelineState {
  const o = (raw ?? {}) as Loose
  let stages: Stage[] = []
  const rawStages = pick<unknown>(o, 'stages', 'steps')
  if (Array.isArray(rawStages)) {
    stages = rawStages.map((s, i) => {
      if (typeof s === 'string') return { key: s, label: STAGE_LABELS[s] ?? s, status: 'pending' as StageStatus }
      const key = str(s, 'key', 'name', 'stage', 'id') ?? `stage-${i}`
      const rawStatus = str(s, 'status', 'state')
      return {
        key,
        label: str(s, 'title', 'label') ?? STAGE_LABELS[key] ?? key,
        status: normalizeStatus(rawStatus),
        rawStatus,
        detail: str(s, 'detail', 'message', 'summary', 'note'),
        error: str(s, 'error'),
        startedAt: str(s, 'started', 'started_at'),
        finishedAt: str(s, 'finished', 'finished_at', 'completed_at'),
        gate: str(s, 'gate'),
        result: pick(s, 'result'),
      }
    })
  } else if (rawStages && typeof rawStages === 'object') {
    stages = Object.entries(rawStages as Loose).map(([key, v]) => {
      const rawStatus = typeof v === 'string' ? v : str(v, 'status', 'state')
      return {
        key,
        label: STAGE_LABELS[key] ?? key,
        status: normalizeStatus(rawStatus),
        rawStatus,
        detail: typeof v === 'object' ? str(v, 'detail', 'message') : undefined,
        error: typeof v === 'object' ? str(v, 'error') : undefined,
      }
    })
  }
  if (stages.length === 0) {
    stages = DEFAULT_ORDER.map((key) => ({ key, label: STAGE_LABELS[key], status: 'pending' as StageStatus }))
  }

  const g = pick<unknown>(o, 'waiting_gate', 'waiting_for', 'awaiting_decision', 'pending_gate', 'gate', 'decision_required', 'awaiting', 'waiting_gate')
  let gate: Gate | undefined
  if (g) {
    const gateId = typeof g === 'string' ? g : (str(g, 'key', 'gate', 'id', 'name') ?? '')
    if (gateId) {
      const kind = gateKind(gateId)
      const meta = kind ? GATE_META[kind] : undefined
      const opts = typeof g === 'object' ? normalizeOptions(pick(g, 'choices', 'options')) : []
      gate = {
        gate: gateId,
        title: (typeof g === 'object' ? str(g, 'title', 'label') : undefined) ?? meta?.title ?? `Точка рішення: ${gateId}`,
        question: (typeof g === 'object' ? str(g, 'question', 'description', 'prompt') : undefined) ?? meta?.question,
        options: opts.length ? opts : (meta?.options ?? [
          { value: 'approve', label: 'Прийняти' },
          { value: 'revise', label: 'Доопрацювати' },
          { value: 'reject', label: 'Відхилити' },
        ]),
        context: typeof g === 'object' ? (g as Loose) : undefined,
      }
    }
  }

  const statusStr = str(o, 'status', 'state')
  const top = (statusStr ?? '').toLowerCase()
  const stopped = top === 'done' && stages.some((s) => s.status === 'pending')
  const running = top
    ? top === 'running' || top === 'queued'
    : Boolean(pick(o, 'running', 'is_running')) || stages.some((s) => s.status === 'running')

  return { stages, running, gate, status: stopped ? 'stopped' : statusStr, message: str(o, 'error', 'message', 'detail') }
}

export const PIPELINE_STATUS: Record<string, string> = {
  idle: 'не запускався',
  running: 'виконується',
  waiting: 'чекає рішення людини',
  paused: 'зупинено людиною',
  stopped: 'зупинено рішенням команди',
  failed: 'помилка',
  done: 'завершено',
}

const RESULT_LABELS: Record<string, string> = {
  findings: 'знахідок',
  respondents: 'респондентів',
  unverified_transcripts: 'незвірених розшифровок',
  codes: 'кодів',
  assignments: 'призначень кодів',
  rejected: 'відхилено цитат',
  themes: 'тем',
  signals: 'сигналів',
  alternatives: 'альтернатив',
  questions: 'питань',
  alpha: 'α',
  kappa: 'κ',
  fragments: 'фрагментів',
  rejected_quotes: 'відхилено вигаданих цитат',
  new_codes: 'нових кодів',
  ambiguous: 'неоднозначних',
  disputed: 'спірних фрагментів',
  dropped: 'вилучено',
  n_fragments: 'фрагментів у перевірці',
  weak_codes: 'слабких кодів',
  refutations: 'спростувань',
  segments: 'сегментів',
  ladders: 'драбин',
  say_do_gaps: 'розривів «слова — дії»',
  lead_users: 'лідерів-користувачів',
  dropped_quotes: 'відкинутих цитат',
  checked: 'перевірено скептиком',
  hypotheses: 'гіпотез',
  kano: 'властивостей Кано',
}

const SOURCE_LABELS: Record<string, string> = { form: 'форми', interview: 'інтерв’ю', transcript: 'розшифровки' }

/** Короткий людський опис результату етапу: «респондентів: 41 · форми 30, інтерв’ю 8». */
export function describeResult(result: unknown): string | undefined {
  if (result === undefined || result === null) return undefined
  if (typeof result !== 'object') return String(result)
  const parts: string[] = []
  for (const [k, v] of Object.entries(result as Loose)) {
    if (v === null || v === undefined) continue
    if (typeof v === 'number' || typeof v === 'string' || typeof v === 'boolean') {
      const label = RESULT_LABELS[k] ?? k.replace(/_/g, ' ')
      const val = typeof v === 'number' && !Number.isInteger(v) ? v.toFixed(2) : String(v)
      parts.push(label.length <= 2 ? `${label} = ${val}` : `${label}: ${val}`)
    } else if (typeof v === 'object' && !Array.isArray(v)) {
      const inner = Object.entries(v as Loose)
        .filter(([, x]) => typeof x === 'number' || typeof x === 'string')
        .map(([ik, x]) => `${SOURCE_LABELS[ik] ?? RESULT_LABELS[ik] ?? ik} ${x}`)
      if (inner.length) parts.push(`${k === 'widened' ? 'другий прохід: ' : ''}${inner.join(', ')}`)
    } else if (Array.isArray(v)) {
      parts.push(`${RESULT_LABELS[k] ?? k}: ${v.length}`)
    }
  }
  return parts.join(' · ') || undefined
}
