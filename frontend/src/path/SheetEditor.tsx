import { useEffect, useId, useState } from 'react'
import { Plus } from 'lucide-react'
import { Spinner } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import { Grow, SaveNote, useAutosave, Trouble } from './bits'
import type { Sheet, SheetField, SheetRow } from './types'

/** Таблиця або форма кроку. Зберігається під час набору, кнопки «Зберегти» немає навмисно. */
export function SheetEditor({ sheetKey, onSaved, heading = true }: { sheetKey: string; onSaved?: () => void; heading?: boolean }) {
  const { id } = useProject()
  const q = useApi(() => pathApi(id).sheet(sheetKey), [id, sheetKey])
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  return <Form key={sheetKey} sheet={q.data} heading={heading} save={(data) => pathApi(id).saveSheet(sheetKey, data).then(() => onSaved?.())} />
}

function Form({ sheet, save, heading }: { sheet: Sheet; save: (d: Sheet['data']) => Promise<unknown>; heading: boolean }) {
  const { canTake } = useProject()
  const start = () => {
    if (!sheet.rows) return [sheet.data as SheetRow]
    const rows = sheet.data as SheetRow[]
    if (rows.length) return rows
    return sheet.preset?.length ? sheet.preset : [{}]
  }
  const [rows, setRows] = useState<SheetRow[]>(start)
  const { state, why, change } = useAutosave<SheetRow[]>((v) => save(sheet.rows ? v.filter((r) => Object.keys(r).length) : (v[0] ?? {})))
  const [fresh, setFresh] = useState(-1)
  const set = (next: SheetRow[]) => {
    setRows(next)
    change(next)
  }
  const patch = (i: number, field: string, v: string | number | boolean) => set(rows.map((r, k) => (k === i ? { ...r, [field]: v } : r)))
  const full = sheet.max !== null && sheet.max !== undefined && rows.length >= sheet.max

  return (
    <div className="flex flex-col gap-6">
      {heading && <h2 className="font-serif text-2xl">{sheet.title}</h2>}
      {sheet.note && <p className="max-w-2xl text-muted-foreground">{sheet.note}</p>}
      <fieldset disabled={!canTake} className="flex min-w-0 flex-col gap-8">
        <legend className="sr-only">{sheet.title}</legend>
        {rows.map((row, i) => (
          <div key={i} className={sheet.rows ? 'grid gap-4 border-t border-border pt-6 sm:grid-cols-2' : 'flex max-w-2xl flex-col gap-6'}>
            {sheet.fields.map((f, k) => (
              <Cell key={f.id} field={f} value={row[f.id]} focus={i === fresh && k === 0} onChange={(v) => patch(i, f.id, v)} />
            ))}
            {sheet.rows && rows.length > 1 && canTake && (
              <button type="button" onClick={() => set(rows.filter((_, k) => k !== i))} className="w-fit cursor-pointer text-muted-foreground underline underline-offset-4 sm:col-span-2">
                Прибрати рядок {i + 1}
              </button>
            )}
          </div>
        ))}
      </fieldset>
      <div className="flex flex-wrap items-center gap-6">
        {sheet.rows && canTake && !full && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setRows([...rows, {}])
              setFresh(rows.length)
            }}
          >
            <Plus aria-hidden /> Додати рядок
          </Button>
        )}
        {full && <p className="text-muted-foreground">Більше ніж {sheet.max} не треба.</p>}
        <SaveNote state={state} why={why} />
      </div>
    </div>
  )
}

function Cell({ field: f, value, onChange, focus }: { field: SheetField; value: string | number | boolean | undefined; onChange: (v: string | number | boolean) => void; focus: boolean }) {
  const id = useId()
  const [text, setText] = useState(value === undefined ? '' : String(value))
  useEffect(() => {
    if (focus) document.getElementById(id)?.focus()
  }, [focus, id])
  if (f.kind === 'tick')
    return (
      <label className="flex cursor-pointer items-start gap-3 self-end py-3">
        <input type="checkbox" className="mt-1 size-5 shrink-0 accent-foreground" checked={value === true} onChange={(e) => onChange(e.target.checked)} />
        <span>
          {f.label}
          {f.must && <span className="text-muted-foreground"> — без цього рядок не збережеться</span>}
        </span>
      </label>
    )
  if (f.kind === 'choice')
    return (
      <div className="flex flex-col gap-2">
        <label htmlFor={id} className="font-bold">
          {f.label}
        </label>
        <select id={id} value={String(value ?? '')} onChange={(e) => onChange(e.target.value)} className="h-12 w-full cursor-pointer rounded-md border-2 border-dashed border-input bg-background px-4 text-base">
          <option value="">Оберіть…</option>
          {Object.entries(f.options).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
    )
  const common = {
    id,
    value: text,
    onChange: (e: { target: { value: string } }) => {
      setText(e.target.value)
      onChange(e.target.value)
    },
    'aria-describedby': f.hint ? `${id}-h` : undefined,
  }
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="font-bold">
        {f.label}
      </label>
      {f.long ? <Grow {...common} rows={3} className="min-h-24 text-base" /> : <Input {...common} type={f.kind === 'date' ? 'date' : 'text'} inputMode={f.kind === 'number' ? 'decimal' : undefined} />}
      {f.hint && (
        <p id={`${id}-h`} className="text-muted-foreground">
          Наприклад: {f.hint}
        </p>
      )}
    </div>
  )
}
