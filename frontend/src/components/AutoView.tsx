import { Table, TBody, TD, TH, THead, TR } from './ui/table'
import { textOf, type Loose } from '@/lib/utils'

const LABELS: Record<string, string> = {
  kano: 'Модель Кано',
  maxdiff: 'MaxDiff',
  max_diff: 'MaxDiff',
  van_westendorp: 'Van Westendorp',
  price: 'Ціна',
  pricing: 'Ціна',
  semantic_differential: 'Семантичний диференціал',
  questions: 'Питання',
  items: 'Елементи',
  category: 'Категорія',
  attribute: 'Атрибут',
  score: 'Оцінка',
  summary: 'Підсумок',
  verdict: 'Висновок',
  evidence: 'Докази',
  risks: 'Ризики',
  premortem: 'Premortem',
  reference_class: 'Клас подібних рішень',
  range: 'Діапазон',
  confidence: 'Впевненість',
  notes: 'Нотатки',
  positioning: 'Позиціонування',
  strengths: 'Сильні сторони',
  weaknesses: 'Слабкі сторони',
  tier: 'Рівень ринку',
  status: 'Статус',
  claims: 'Твердження',
  text: 'Текст',
  title: 'Назва',
  name: 'Назва',
  description: 'Опис',
  better: 'Better',
  worse: 'Worse',
  opp: 'Оптимальна ціна (OPP)',
  ipp: 'Байдужа ціна (IPP)',
  pmc: 'Нижня межа (PMC)',
  pme: 'Верхня межа (PME)',
  n: 'n',
  unknowns: 'Що невідомо',
  target_segments: 'Цільові сегменти',
  recruitment_channels: 'Канали рекрутингу',
  planned_forms: 'Заплановано форм',
  planned_interviews: 'Заплановано інтерв’ю',
  interview_split: 'Розподіл інтерв’ю',
  written: 'письмові',
  audio_transcribed_by_external_service: 'аудіо, розшифровані стороннім сервісом',
  age_restriction: 'Вікове обмеження',
  consent: 'Згода',
  reference_class_outcomes: 'Результати класу',
  adjustments: 'Поправки',
  effect_range: 'Діапазон ефекту',
  signal_keys: 'Сигнали',
  functional: 'Функціональне питання',
  dysfunctional: 'Дисфункціональне питання',
  item: 'Елемент',
  question: 'Питання',
  url: 'Посилання',
  reliability: 'Надійність',
  audience: 'Аудиторія',
  aesthetic: 'Естетика',
  price_note: 'Ціни',
  gaps: 'Чого бракує покупцям',
  comparability: 'Наскільки можна порівнювати',
  overlap: 'Перетин із нашим брендом',
  said_for: 'Що люди самі кажуть на користь',
  said_against: 'Що люди самі кажуть проти',
  data_says: 'Що кажуть дані',
  supporting_signals: 'Сигнали на підтримку',
  contradicting_signals: 'Сигнали, що суперечать',
  dna_fit: 'Відповідність ДНК бренду',
  competitor_note: 'Поруч із конкурентами',
  pre_mortem: 'Чому могло б провалитися',
  cheapest_test: 'Найдешевший тест',
  insufficient_evidence: 'Чого бракує в даних',
  quotes: 'Цитати із сигналів',
  for: 'За',
  against: 'Проти',
  quote: 'Цитата',
  respondent: 'Респондент',
  fragment: 'Фрагмент',
  signal: 'Сигнал',
}

export function labelOf(k: string) {
  return LABELS[k] ?? k.replace(/_/g, ' ')
}

function isPlainObj(v: unknown): v is Loose {
  return !!v && typeof v === 'object' && !Array.isArray(v)
}

function fmt(v: unknown): string {
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(3).replace(/0+$/, '').replace(/\.$/, '')
  if (typeof v === 'boolean') return v ? 'так' : 'ні'
  return textOf(v)
}

/** Толерантний перегляд довільної структури відповіді: таблиці для масивів об'єктів, списки, пари ключ-значення. */
export function AutoView({ data, depth = 0 }: { data: unknown; depth?: number }) {
  if (data === undefined || data === null || data === '') return <span className="text-muted-foreground">—</span>
  if (typeof data !== 'object') return <span>{fmt(data)}</span>
  if (Array.isArray(data)) {
    if (data.length === 0) return <span className="text-muted-foreground">—</span>
    if (data.every((x) => isPlainObj(x))) {
      const cols = Array.from(new Set(data.flatMap((x) => Object.keys(x as Loose)))).slice(0, 8)
      const simple = cols.filter((c) => data.every((x) => { const v = (x as Loose)[c]; return v === undefined || v === null || typeof v !== 'object' || (Array.isArray(v) && v.every((y) => typeof y !== 'object')) }))
      if (simple.length >= 1 && simple.length === cols.length) {
        return (
          <Table>
            <THead>
              <TR>
                {cols.map((c) => (
                  <TH key={c}>{labelOf(c)}</TH>
                ))}
              </TR>
            </THead>
            <TBody>
              {data.map((row, i) => (
                <TR key={i}>
                  {cols.map((c) => (
                    <TD key={c} className={typeof (row as Loose)[c] === 'number' ? 'tabular-nums' : ''}>
                      {fmt((row as Loose)[c]) || '—'}
                    </TD>
                  ))}
                </TR>
              ))}
            </TBody>
          </Table>
        )
      }
      return (
        <div className="flex flex-col gap-3">
          {data.map((x, i) => (
            <div key={i} className="rounded-md border border-border p-3">
              <AutoView data={x} depth={depth + 1} />
            </div>
          ))}
        </div>
      )
    }
    return (
      <ul className="list-disc space-y-0.5 pl-5">
        {data.map((x, i) => (
          <li key={i}>{typeof x === 'object' ? <AutoView data={x} depth={depth + 1} /> : fmt(x)}</li>
        ))}
      </ul>
    )
  }
  const entries = Object.entries(data as Loose).filter(([, v]) => v !== undefined && v !== null)
  return (
    <dl className="flex flex-col gap-2 text-sm">
      {entries.map(([k, v]) => (
        <div key={k} className={typeof v === 'object' ? 'flex flex-col gap-1' : 'flex flex-wrap gap-x-2'}>
          <dt className={depth === 0 && typeof v === 'object' ? 'label-caps text-muted-foreground' : 'font-medium'}>{labelOf(k)}{typeof v === 'object' ? '' : ':'}</dt>
          <dd className="min-w-0">
            <AutoView data={v} depth={depth + 1} />
          </dd>
        </div>
      ))}
    </dl>
  )
}
