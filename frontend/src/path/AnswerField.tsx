import { useEffect, useId, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import { list } from '@/lib/utils'
import { pathApi } from './api'
import { Grow } from './bits'
import type { Answer, Question } from './types'

export type Patch = Partial<Pick<Answer, 'text' | 'value' | 'unknown'>>

interface Props {
  q: Question
  labelledBy: string
  onChange: (p: Patch) => void
}

/** Поле під вид запитання. Кожне віддає рівно те, що чекає сервер. */
export function AnswerField({ q, labelledBy, onChange }: Props) {
  switch (q.kind) {
    case 'choice':
      return <Choice q={q} labelledBy={labelledBy} onChange={onChange} />
    case 'number':
      return <NumberField q={q} labelledBy={labelledBy} onChange={onChange} />
    case 'forecast':
      return <Forecast q={q} labelledBy={labelledBy} onChange={onChange} />
    case 'names':
      return <Names q={q} labelledBy={labelledBy} onChange={onChange} />
    case 'votes':
      return <Votes q={q} labelledBy={labelledBy} onChange={onChange} />
    default:
      return <Text q={q} labelledBy={labelledBy} onChange={onChange} />
  }
}

function Text({ q, labelledBy, onChange }: Props) {
  const [text, setText] = useState(q.answer?.text ?? '')
  return (
    <Grow
      aria-labelledby={labelledBy}
      autoFocus
      rows={5}
      value={text}
      placeholder={q.kind === 'list' ? 'Кожна думка з нового рядка' : undefined}
      onChange={(e) => {
        setText(e.target.value)
        onChange({ text: e.target.value })
      }}
    />
  )
}

function NumberField({ q, labelledBy, onChange }: Props) {
  const [raw, setRaw] = useState(q.answer?.value === null || q.answer?.value === undefined ? '' : String(q.answer.value))
  const [text, setText] = useState(q.answer?.text ?? '')
  const unit = useId()
  const wrong = raw.trim() !== '' && !Number.isFinite(toNumber(raw))
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-3">
        <Input
          autoFocus
          aria-labelledby={labelledBy}
          aria-describedby={unit}
          aria-invalid={wrong}
          inputMode="decimal"
          className="w-40 text-lg"
          value={raw}
          onChange={(e) => {
            setRaw(e.target.value)
            const v = toNumber(e.target.value)
            if (e.target.value.trim() === '') onChange({ value: null })
            else if (Number.isFinite(v)) onChange({ value: v })
          }}
        />
        <span id={unit} className="text-muted-foreground">
          {q.unit}
        </span>
      </div>
      {wrong && <p role="alert">Тут потрібне число</p>}
      {q.with_text && (
        <Grow
          aria-label="Словами"
          rows={3}
          placeholder="Словами"
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            onChange({ text: e.target.value })
          }}
        />
      )}
    </div>
  )
}

export const toNumber = (s: string) => (s.trim() === '' ? Number.NaN : Number(s.replace(/\s/g, '').replace(',', '.')))

function Choice({ q, labelledBy, onChange }: Props) {
  const [picked, setPicked] = useState<string[]>(() => (Array.isArray(q.answer?.value) ? (q.answer.value as string[]) : []))
  const [own, setOwn] = useState(q.answer?.text ?? '')
  const field = useId()
  const toggle = (id: string) => {
    const next = q.multi ? (picked.includes(id) ? picked.filter((x) => x !== id) : [...picked, id]) : [id]
    setPicked(next)
    onChange({ value: next })
  }
  return (
    <div role="group" aria-labelledby={labelledBy} className="flex flex-col gap-2">
      {q.multi && <p className="text-muted-foreground">Можна вибрати кілька</p>}
      {q.options.map((o) => (
        <label key={o.id} className="flex min-h-12 cursor-pointer items-center gap-3 rounded-md border-2 border-dashed border-input px-4 py-2 text-lg has-checked:border-solid has-checked:border-foreground has-focus-visible:outline-2 has-focus-visible:outline-ring">
          <input type={q.multi ? 'checkbox' : 'radio'} name={q.id} className="size-5 shrink-0 accent-foreground" checked={picked.includes(o.id)} onChange={() => toggle(o.id)} />
          {o.text}
        </label>
      ))}
      {q.with_text && (
        <div className="mt-2 flex flex-col gap-2">
          <label htmlFor={field}>Свій варіант</label>
          <Input
            id={field}
            className="text-lg"
            value={own}
            onChange={(e) => {
              setOwn(e.target.value)
              onChange({ text: e.target.value })
            }}
          />
        </div>
      )}
    </div>
  )
}

const CHANCES = [
  { p: 0.5, t: 'п’ятдесят на п’ятдесят' },
  { p: 0.7, t: 'швидше так' },
  { p: 0.9, t: 'майже певен' },
]

function Forecast({ q, labelledBy, onChange }: Props) {
  type Row = { statement: string; probability: number }
  const [rows, setRows] = useState<Row[]>(() => {
    const had = Array.isArray(q.answer?.value) ? (q.answer.value as Row[]) : []
    return [...had, ...Array.from({ length: Math.max(0, 3 - had.length) }, () => ({ statement: '', probability: 0.7 }))]
  })
  const set = (i: number, patch: Partial<Row>) => {
    const next = rows.map((r, k) => (k === i ? { ...r, ...patch } : r))
    setRows(next)
    onChange({ value: next.filter((r) => r.statement.trim()) })
  }
  return (
    <div role="group" aria-labelledby={labelledBy} className="flex flex-col gap-6">
      {rows.map((r, i) => (
        <div key={i} className="flex flex-col gap-2">
          <Input autoFocus={i === 0} aria-label={`Думка ${i + 1}`} placeholder="Скажуть, що…" className="text-lg" value={r.statement} onChange={(e) => set(i, { statement: e.target.value })} />
          <label className="flex flex-wrap items-center gap-3 text-muted-foreground">
            Наскільки ти в цьому певен
            <select className="h-12 cursor-pointer rounded-md border-2 border-dashed border-input bg-background px-3 text-foreground" value={r.probability} onChange={(e) => set(i, { probability: Number(e.target.value) })}>
              {!CHANCES.some((c) => c.p === r.probability) && <option value={r.probability}>{Math.round(r.probability * 100)} зі 100</option>}
              {CHANCES.map((c) => (
                <option key={c.p} value={c.p}>
                  {c.t}
                </option>
              ))}
            </select>
          </label>
        </div>
      ))}
    </div>
  )
}

function Names({ q, labelledBy, onChange }: Props) {
  type Row = { name: string; meaning: string }
  const [rows, setRows] = useState<Row[]>(() => (Array.isArray(q.answer?.value) && q.answer.value.length ? (q.answer.value as Row[]) : [{ name: '', meaning: '' }]))
  const put = (next: Row[]) => {
    setRows(next)
    onChange({ value: next.filter((r) => r.name.trim()) })
  }
  return (
    <div role="group" aria-labelledby={labelledBy} className="flex flex-col gap-4">
      {rows.map((r, i) => (
        <div key={i} className="flex items-start gap-2">
          <div className="grid flex-1 gap-2 sm:grid-cols-[1fr_2fr]">
            <Input autoFocus={i === rows.length - 1} aria-label={`Назва ${i + 1}`} placeholder="Назва" value={r.name} onChange={(e) => put(rows.map((x, k) => (k === i ? { ...x, name: e.target.value } : x)))} />
            <Input aria-label={`Сенс назви ${i + 1}`} placeholder="Що вона означає" value={r.meaning} onChange={(e) => put(rows.map((x, k) => (k === i ? { ...x, meaning: e.target.value } : x)))} />
          </div>
          {rows.length > 1 && (
            <button type="button" aria-label={`Прибрати назву ${i + 1}`} className="flex size-12 cursor-pointer items-center justify-center" onClick={() => put(rows.filter((_, k) => k !== i))}>
              <X aria-hidden className="size-4" />
            </button>
          )}
        </div>
      ))}
      {rows.length < 10 && (
        <button type="button" className="flex h-12 w-fit cursor-pointer items-center gap-2 font-bold underline underline-offset-4" onClick={() => setRows([...rows, { name: '', meaning: '' }])}>
          <Plus aria-hidden className="size-4" /> Ще одна назва
        </button>
      )}
    </div>
  )
}

function Votes({ q, labelledBy, onChange }: Props) {
  const { id } = useProject()
  type Vote = { vote?: 'yes' | 'no'; why?: string }
  const items = useApi(() => pathApi(id).get('/collection'), [id])
  const [votes, setVotes] = useState<Record<string, Vote>>(() => (q.answer?.value && typeof q.answer.value === 'object' ? (q.answer.value as Record<string, Vote>) : {}))
  const [touched, setTouched] = useState(false)
  useEffect(() => {
    if (touched) onChange({ value: Object.fromEntries(Object.entries(votes).filter(([, v]) => v.vote)) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [votes])
  const set = (key: string, p: Vote) => {
    setTouched(true)
    setVotes((v) => ({ ...v, [key]: { ...v[key], ...p } }))
  }
  const rows = list(items.data, 'items')
  if (items.data && !rows.length) return <p>Речей у колекції ще немає. Додайте їх на зустрічі 6, і тут з’явиться, за що голосувати.</p>
  return (
    <div role="group" aria-labelledby={labelledBy} className="flex flex-col gap-8">
      {rows.map((it) => {
        const key = String(it.id)
        return (
          <fieldset key={key} className="flex flex-col gap-2">
            <legend className="mb-2 text-lg font-bold">{it.name}</legend>
            <div className="flex gap-2">
              {(['yes', 'no'] as const).map((v) => (
                <label key={v} className="flex min-h-12 flex-1 cursor-pointer items-center gap-2 rounded-md border-2 border-dashed border-input px-4 has-checked:border-solid has-checked:border-foreground has-focus-visible:outline-2 has-focus-visible:outline-ring">
                  <input type="radio" name={`vote-${key}`} className="size-5 accent-foreground" checked={votes[key]?.vote === v} onChange={() => set(key, { vote: v })} />
                  {v === 'yes' ? 'вірю' : 'не вірю'}
                </label>
              ))}
            </div>
            <Input aria-label={`Чому: ${it.name}`} placeholder="Чому" value={votes[key]?.why ?? ''} onChange={(e) => set(key, { why: e.target.value })} />
          </fieldset>
        )
      })}
    </div>
  )
}

export const answered = (a: Answer | null | undefined) =>
  !!a && (a.unknown || !!a.text?.trim() || (a.value !== null && a.value !== undefined && a.value !== '' && !(typeof a.value === 'object' && !Object.keys(a.value as object).length)))
