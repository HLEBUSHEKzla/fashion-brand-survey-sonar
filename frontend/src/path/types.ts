/** Форми відповідей /journey. Описано лише те, що малюють екрани шляху. */

export type HintLevel = 'stop' | 'warn' | 'note'

export interface Hint {
  code: string
  level: HintLevel
  text: string
  why: string
  source: string
  do: string
  to: string
  topic: string
  blocks: string
  quote?: string
  second_quote?: string
  note?: string
  /** тримається на закритій відповіді, тож видно її лише автору */
  only_you?: boolean
  /** чого бракує попередньому кроку: такі вказівки стоять одним переліком */
  gap?: { title: string; lack: string[] }
}

export interface OpenQuestion {
  question_id: string
  text: string
  topic_id: string
  step: number
  needed_at: number
  who: string
  mine: boolean
}

export interface Pack {
  id: string
  title: string
  kind: 'category' | 'situation'
  active: boolean
  auto: boolean
  steps: number[]
}

export interface StepShort {
  n: number
  key: string
  title: string
  state: string
  state_words: string
  current: boolean
  future: boolean
  /** кроки 9–11: черга до них доходить після рішення про партію */
  later: boolean
}

export interface PathOverview {
  current: number
  opened: number
  host: boolean
  participant: boolean
  people: { name: string; label: string; me: boolean }[]
  steps: StepShort[]
}

/** Вміст кроку. Він той самий до кроку, під час і після: змінюються лише позначки «є». */
export interface Contents {
  minutes: number
  parts: Record<string, string>
  questions: { id: string; part: number; text: string; why: string; host: boolean; private: boolean; can: boolean; done: boolean }[]
  deeper_list: { id: string; text: string; done: boolean }[]
  topics: { id: string; title: string; ask: string; point: boolean; night: boolean; options: string[]; outcome: Decision['outcome'] | null }[]
  work: string[]
  sheets: { id: string; title: string; note: string; fields: string[]; filled: boolean }[]
  bring: { text: string; ok: boolean; do: string; how: string; to: string }[]
  minimum: { text: string; ok: boolean }[]
  after: { out: string; back: string; enough: string; early: string | null }
}

export interface PathMap extends Omit<PathOverview, 'steps'> {
  steps: (StepShort & Contents & { heading: string; goal: string })[]
}

export interface Decision {
  id: number
  step: number
  topic_id: string
  slot: string
  outcome: 'agreed' | 'check' | 'later'
  outcome_label: string
  statement: string
  option: string
  reason: string
  ground: string
  ground_label: string
  objections: Objection[]
  version: number
  stale: { because: string }[]
  by: string
  created_at: string
  title: string
}

export interface Objection {
  text: string
  quote?: string
}

export interface StepView extends Contents {
  n: number
  key: string
  title: string
  heading: string
  goal: string
  lesson: string
  glossary: string
  state: string
  state_words: string
  now: { title: string; text: string; button: string | null; to: string | null; ahead?: boolean; other?: { text: string; to: string } }
  hints: Hint[]
  dismissed: { code: string; text: string; reason: string; by: string; only_you: boolean }[]
  model: { needed: boolean; price: number }
  people: { name: string; sent: boolean }[]
  me: { participant: boolean; host: boolean; sent: boolean }
  meeting: { open: boolean; at: string } | null
  meeting_price: number
  differ: string[]
  decisions: Decision[]
  returns: { topic_id: string; title: string; step: number; note: string }[]
  open_questions: OpenQuestion[]
  before: Contents['after'] | null
  deeper: number
  /** записане до появи шляху: матеріал для першої зустрічі */
  had: { title: string; text: string }[]
  results_open: boolean
  extra: { funding?: { name: string; gives: string; costs: string }[]; maker_questions?: string[]; sensitive_check?: string }
  next: { n: number; title: string; heading: string } | null
}

export type AnswerValue = unknown

export interface Answer {
  text: string
  value: AnswerValue
  unknown: boolean
  sent: boolean
  private: boolean
  clarify: string
}

export interface Question {
  id: string
  part: number
  text: string
  why: string
  used_in: string
  topic: string
  kind: 'text' | 'list' | 'number' | 'choice' | 'names' | 'forecast' | 'votes'
  unit: string
  weak: string
  strong: string
  options: { id: string; text: string }[]
  multi: boolean
  private: boolean
  secret: boolean
  host: boolean
  with_text: boolean
  helper: string | null
  answer: Answer | null
}

export interface PrepareView {
  step: number
  title: string
  minutes: number
  lesson: string
  parts: Record<string, string>
  questions: Question[]
  deeper: { id: string; text: string; answer: Answer | null }[]
}

export interface Topic {
  id: string
  title: string
  ask: string
  helper: string | null
  many: boolean
  night: boolean
  ground: string
  grounds: { id: string; label: string }[]
  on_guess: boolean
  sheet: Sheet | null
  answers: { question: string; question_id: string; items: { who: string; text: string; unknown?: boolean }[] }[]
  view: { verdict: 'agree' | 'differ' | 'unknown' | 'solo' | 'one'; changed?: boolean; quotes: { who: string; quote: string }[]; only_one: { who: string; quote: string }[]; note: string; objections?: Objection[] } | null
  hints: Hint[]
  decision: Decision | null
  point: number | null
  options: { id: string; text: string }[]
  opinions: { mine: { text: string; option: string } | null; waiting: string[]; open: boolean; items: { who: string; text: string; option: string }[] } | null
  evidence: Evidence | null
  stops?: Hint[]
  price?: number
  archetypes: { name: string; about: string; because: { text: string; who: string[] }[] }[]
}

export interface EvidenceItem {
  title: string
  text: string
  level?: number
  people?: number
  kind?: string
  only_words?: boolean
  quotes: { quote: string; who: string }[]
}

export interface Evidence {
  for: EvidenceItem[]
  against: EvidenceItem[]
  margins: { title: string; text: string }[]
}

export interface Meeting {
  step: number
  title: string
  position: number
  closed: boolean
  order: { id: string; title: string; outcome: string | null }[]
  topic: Topic
  deeper: { question_id: string; question: string; items: { who: string; text: string }[] }[]
  price: number
  people: { label: string; name: string }[]
}

export interface Settled {
  title: string
  text: string
  reason: string
  ground: string
}

export interface Summary {
  step: number
  title: string
  agreed: Settled[]
  check: Settled[]
  later: Settled[]
  after: StepView['after']
  copy: string
  /** партію вирішено замовити: у підсумку видно, на чому тримається кожна річ */
  ordered: boolean
}

export interface SheetField {
  id: string
  label: string
  hint: string
  kind: 'text' | 'number' | 'choice' | 'tick' | 'date'
  options: Record<string, string>
  long: boolean
  must: boolean
}

export type SheetRow = Record<string, string | number | boolean>

export interface Sheet {
  step: number
  id: string
  title: string
  note: string
  rows: boolean
  max: number | null
  preset: SheetRow[]
  fields: SheetField[]
  data: SheetRow | SheetRow[]
}
