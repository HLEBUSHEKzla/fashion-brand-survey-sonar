import { useEffect, useState } from 'react'
import { Download, Lock, Pencil, Users } from 'lucide-react'
import { api, downloadAuthed } from '@/lib/api'
import { arr, list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { InlineError } from '@/components/states'
import { BudgetNote } from '@/components/BudgetNote'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'

/** Критерії рішення: записуються ДО збору даних; після імпорту результатів — лише перегляд. */
export function CriteriaCard({ projectId, q, locked, canEdit, onSaved }: { projectId: string; q: Loose; locked: boolean; canEdit: boolean; onSaved: () => void }) {
  const initial = Array.isArray(pick(q, 'criteria')) ? arr<unknown>(q, 'criteria').map(textOf).join('\n') : (str(q, 'criteria') ?? '')
  const [text, setText] = useState(initial)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const [msg, setMsg] = useState<string>()
  useEffect(() => setText(initial), [initial])
  async function save() {
    setPending(true)
    setError(undefined)
    setMsg(undefined)
    try {
      const crit = text.split('\n').map((x) => x.trim()).filter(Boolean)
      await api.putQuestionnaire(projectId, { ...q, criteria: crit })
      setMsg('Критерії збережено.')
      onSaved()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card className="mb-8">
      <CardContent className="flex flex-col gap-3 p-5">
        <h2 className="flex items-center gap-2 font-semibold">
          {locked && <Lock className="size-4 text-muted-foreground" aria-hidden />} Критерії рішення
        </h2>
        <p className="text-sm text-muted-foreground">
          Запишіть до збору відповідей, за яких результатів команда вважатиме альтернативу підтвердженою, напр. «CS+ властивості A ≥ 0,5 і нижня межа ДІ вище 0,3» або «OPP не нижче 450 грн». Якщо
          формулювати критерії після того, як побачили дані, їх легко підігнати під бажаний висновок.
        </p>
        <Field label="Один критерій на рядок" htmlFor="w2-crit">
          <Textarea id="w2-crit" value={text} onChange={(e) => setText(e.target.value)} disabled={locked || !canEdit} className="min-h-[90px]" />
        </Field>
        {locked && <p className="text-xs text-muted-foreground">Результати вже імпортовано — критерії зафіксовано.</p>}
        <InlineError message={error} />
        {msg && <p role="status" className="text-sm text-primary">{msg}</p>}
        {!locked && canEdit && (
          <div>
            <Button variant="outline" onClick={save} disabled={pending}>
              {pending ? 'Зберігаємо…' : 'Зберегти критерії'}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

/** Правка тексту анкети вручну: вступ, Кано, MaxDiff, питання про ціну й потреби. */
export function QuestionnaireEditor({ projectId, q, onClose, onSaved }: { projectId: string; q: Loose; onClose: () => void; onSaved: () => void }) {
  const [d, setD] = useState<Loose>(() => structuredClone(q))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const set = (path: (string | number)[], v: string) =>
    setD((x) => {
      const c = structuredClone(x)
      let o: Record<string | number, unknown> = c
      for (const k of path.slice(0, -1)) o = o[k] as Record<string | number, unknown>
      o[path[path.length - 1]] = v
      return c
    })
  async function save() {
    setPending(true)
    setError(undefined)
    try {
      await api.putQuestionnaire(projectId, d)
      onSaved()
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Card className="mb-8 border-primary/40">
      <CardContent className="flex flex-col gap-5 p-5">
        <h2 className="font-semibold">Правка анкети</h2>
        <Field label="Вступ" htmlFor="qe-intro">
          <Textarea id="qe-intro" value={str(d, 'intro') ?? ''} onChange={(e) => set(['intro'], e.target.value)} />
        </Field>
        {list<Loose>(d, 'kano').length > 0 && (
          <fieldset className="flex flex-col gap-3">
            <legend className="mb-1 text-sm font-medium">Кано</legend>
            {list<Loose>(d, 'kano').map((k, i) => (
              <div key={i} className="grid gap-2 rounded-md border border-border p-3 md:grid-cols-3">
                <Input aria-label={`Властивість ${str(k, 'id')}`} value={str(k, 'feature') ?? ''} onChange={(e) => set(['kano', i, 'feature'], e.target.value)} />
                <Input aria-label={`Функціональне питання ${str(k, 'id')}`} value={str(k, 'functional') ?? ''} onChange={(e) => set(['kano', i, 'functional'], e.target.value)} />
                <Input aria-label={`Дисфункціональне питання ${str(k, 'id')}`} value={str(k, 'dysfunctional') ?? ''} onChange={(e) => set(['kano', i, 'dysfunctional'], e.target.value)} />
              </div>
            ))}
          </fieldset>
        )}
        {list<Loose>(d, 'maxdiff_items').length > 0 && (
          <fieldset className="grid gap-2 sm:grid-cols-2">
            <legend className="mb-1 text-sm font-medium">Властивості MaxDiff</legend>
            {list<Loose>(d, 'maxdiff_items').map((it, i) => (
              <Input key={i} aria-label={`Властивість MaxDiff ${str(it, 'id')}`} value={str(it, 'text') ?? ''} onChange={(e) => set(['maxdiff_items', i, 'text'], e.target.value)} />
            ))}
          </fieldset>
        )}
        {list<Loose>(d, 'needs').length > 0 && (
          <fieldset className="grid gap-2 sm:grid-cols-2">
            <legend className="mb-1 text-sm font-medium">Потреби (важливість і задоволеність)</legend>
            {list<Loose>(d, 'needs').map((it, i) => (
              <Input key={i} aria-label={`Потреба ${str(it, 'id')}`} value={str(it, 'text') ?? ''} onChange={(e) => set(['needs', i, 'text'], e.target.value)} />
            ))}
          </fieldset>
        )}
        {list<Loose>(d, 'price_questions').length > 0 && (
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-medium">Питання про ціну</legend>
            {list<Loose>(d, 'price_questions').map((p, i) => (
              <Input key={i} aria-label={`Питання про ціну ${i + 1}`} value={str(p, 'text') ?? ''} onChange={(e) => set(['price_questions', i, 'text'], e.target.value)} />
            ))}
          </fieldset>
        )}
        <InlineError message={error} />
        <div className="flex gap-2">
          <Button onClick={save} disabled={pending}>
            {pending ? 'Зберігаємо…' : 'Зберегти анкету'}
          </Button>
          <Button variant="outline" onClick={onClose}>
            Скасувати
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

/** Панель дій над анкетою: правка, пілот на синтетичних персонах, вивантаження тексту. */
export function QuestionnaireActions({ projectId, canEdit, onEdit, onPiloted }: { projectId: string; canEdit: boolean; onEdit: () => void; onPiloted: () => void }) {
  const [pending, setPending] = useState<string>()
  const [error, setError] = useState<string>()
  async function pilot() {
    setPending('pilot')
    setError(undefined)
    try {
      await api.runPilot(projectId)
      onPiloted()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(undefined)
    }
  }
  async function download() {
    setPending('md')
    setError(undefined)
    try {
      await downloadAuthed(api.questionnaireMdUrl(projectId), 'anketa-druha-khvylia.md')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(undefined)
    }
  }
  return (
    <div className="mb-8 flex flex-wrap items-start gap-2">
      {canEdit && (
        <Button variant="outline" onClick={onEdit}>
          <Pencil aria-hidden /> Редагувати анкету
        </Button>
      )}
      {canEdit && (
        <span className="flex flex-col">
          <Button variant="outline" onClick={pilot} disabled={pending === 'pilot'}>
            <Users aria-hidden /> {pending === 'pilot' ? 'Пілот триває…' : 'Пілот на синтетичних персонах'}
          </Button>
          <BudgetNote className="mt-1" />
        </span>
      )}
      <Button variant="outline" onClick={download} disabled={pending === 'md'}>
        <Download aria-hidden /> Текст для Google Forms (.md)
      </Button>
      <InlineError message={error} />
    </div>
  )
}

export function PilotIssues({ q }: { q: Loose }) {
  const pilot = pick<Loose>(q, 'pilot')
  if (!pilot) return null
  const issues = list<Loose>(pilot, 'issues')
  return (
    <Section
      title="Пілот анкети"
      description="Синтетичні персони проходять анкету і позначають незрозумілі місця. Це лише технічна перевірка формулювань: вона не замінює когнітивних інтерв’ю з 3–5 живими людьми."
      id="pilot-h"
    >
      {issues.length ? (
        <Table caption="Проблеми, знайдені в пілоті">
          <THead>
            <TR>
              <TH>Персона</TH>
              <TH>Питання</TH>
              <TH>Проблема</TH>
              <TH>Пропозиція</TH>
            </TR>
          </THead>
          <TBody>
            {issues.map((x, i) => (
              <TR key={i}>
                <TD className="text-xs">{str(x, 'persona')}</TD>
                <TD className="font-mono text-xs">{str(x, 'item_id')}</TD>
                <TD>{str(x, 'problem')}</TD>
                <TD className="text-muted-foreground">{str(x, 'suggestion')}</TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : (
        <p className="text-sm text-muted-foreground">Проблем не знайдено.</p>
      )}
      {str(pilot, 'note') && <p className="mt-2 text-xs text-muted-foreground">{str(pilot, 'note')}</p>}
    </Section>
  )
}

/** Семантичний диференціал: пари і цільовий профіль бренду, який задає команда. */
export function SemanticTarget({ projectId, q, canEdit, onSaved }: { projectId: string; q: Loose; canEdit: boolean; onSaved: () => void }) {
  const sem = pick<Loose>(q, 'semantic')
  const pairs = list<Loose>(sem, 'pairs')
  const target = (pick<Loose>(sem, 'target') ?? {}) as Loose
  const [vals, setVals] = useState<Record<string, number>>(() => Object.fromEntries(pairs.map((_, i) => [String(i), Number(target[String(i)] ?? 0)])))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  if (!pairs.length) return null
  async function save() {
    setPending(true)
    setError(undefined)
    try {
      await api.putTarget(projectId, vals)
      onSaved()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  return (
    <Section
      title="Семантичний диференціал: цільовий профіль"
      description={`Респонденти оцінюють ${list(sem, 'objects').map((o) => str(o, 'title')).filter(Boolean).join(', ') || 'бренд і конкурентів'} за парами прикметників від −3 до +3. Задайте, яким бренд хоче бути — результати покажуть відстань.`}
      id="sem-h"
    >
      <div className="flex flex-col gap-3">
        {pairs.map((p, i) => (
          <div key={i} className="grid grid-cols-[8rem_1fr_8rem_2.5rem] items-center gap-3 text-sm">
            <span className="text-right">{str(p, 'left')}</span>
            <input
              type="range"
              min={-3}
              max={3}
              step={1}
              value={vals[String(i)] ?? 0}
              disabled={!canEdit}
              onChange={(e) => setVals((v) => ({ ...v, [String(i)]: Number(e.target.value) }))}
              aria-label={`${str(p, 'left')} — ${str(p, 'right')}: цільова позиція`}
              className="accent-[var(--primary)]"
            />
            <span>{str(p, 'right')}</span>
            <span className="tabular-nums text-muted-foreground">{vals[String(i)] > 0 ? `+${vals[String(i)]}` : vals[String(i)]}</span>
          </div>
        ))}
      </div>
      <InlineError message={error} />
      {canEdit && (
        <Button variant="outline" className="mt-3" onClick={save} disabled={pending}>
          {pending ? 'Зберігаємо…' : 'Зберегти цільовий профіль'}
        </Button>
      )}
    </Section>
  )
}

/** Додаткові результати: якість відповідей, opportunity, семантичний профіль. */
export function ExtraResults({ results }: { results: Loose }) {
  const quality = pick<Loose>(results, 'quality')
  const opp = list<Loose>(results, 'opportunity')
  const sem = list<Loose>(results, 'semantic')
  return (
    <>
      {quality && (
        <Section title="Якість відповідей" id="w2-quality-h">
          <p className="text-sm">
            Усього анкет: <span className="font-medium tabular-nums">{num(quality, 'n_total') ?? '—'}</span>
            {num(quality, 'price_excluded') !== undefined && (
              <>
                {' '}
                · виключено з цінового аналізу через нелогічні відповіді: <span className="font-medium tabular-nums">{num(quality, 'price_excluded')}</span>
              </>
            )}
          </p>
          {list<unknown>(quality, 'notes').length > 0 && (
            <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-muted-foreground">
              {list<unknown>(quality, 'notes').map((n, i) => (
                <li key={i}>{textOf(n)}</li>
              ))}
            </ul>
          )}
        </Section>
      )}
      {opp.length > 0 && (
        <Section title="Opportunity: важливість і задоволеність" description="Opportunity = важливість + max(важливість − задоволеність, 0) (Ulwick). Високе значення — важлива потреба, яку погано закрито зараз." id="w2-opp-h">
          <Table caption="Opportunity за потребами">
            <THead>
              <TR>
                <TH>Потреба</TH>
                <TH className="text-right">Важливість</TH>
                <TH className="text-right">Задоволеність</TH>
                <TH className="text-right">Opportunity (95% ДІ)</TH>
              </TR>
            </THead>
            <TBody>
              {opp
                .slice()
                .sort((a, b) => (num(b, 'opportunity') ?? 0) - (num(a, 'opportunity') ?? 0))
                .map((o, i) => {
                  const ci = arr<number>(o, 'ci')
                  return (
                    <TR key={str(o, 'id') ?? i}>
                      <TD>{str(o, 'text')}</TD>
                      <TD className="text-right tabular-nums">{num(o, 'importance')?.toFixed(1) ?? '—'}</TD>
                      <TD className="text-right tabular-nums">{num(o, 'satisfaction')?.toFixed(1) ?? '—'}</TD>
                      <TD className="text-right tabular-nums">
                        {num(o, 'opportunity')?.toFixed(1) ?? '—'}
                        {ci.length === 2 && <span className="block text-xs text-muted-foreground">{ci[0].toFixed(1)}…{ci[1].toFixed(1)}</span>}
                      </TD>
                    </TR>
                  )
                })}
            </TBody>
          </Table>
        </Section>
      )}
      {sem.length > 0 && (
        <Section title="Семантичний профіль" description="Середні оцінки за парами; «відстань» — наскільки профіль далекий від цільового (менше — ближче)." id="w2-sem-h">
          <div className="grid gap-4 md:grid-cols-2">
            {sem.map((o, i) => (
              <Card key={str(o, 'key') ?? i}>
                <CardContent className="p-4">
                  <p className="mb-2 flex items-center gap-2 font-medium">
                    {str(o, 'title')}
                    {num(o, 'distance') !== undefined && <Badge variant="outline">відстань {num(o, 'distance')?.toFixed(2)}</Badge>}
                  </p>
                  <ul className="flex flex-col gap-1 text-xs">
                    {Object.entries((pick<Loose>(o, 'profile') ?? {}) as Loose).map(([k, v]) => {
                      const val = Math.max(-3, Math.min(3, Number(v) || 0))
                      return (
                        <li key={k} className="grid grid-cols-[1fr_6rem_2.5rem] items-center gap-2">
                          <span className="truncate text-muted-foreground">{k}</span>
                          <span className="relative h-2 rounded bg-muted" aria-hidden>
                            <span className="absolute left-1/2 top-0 h-2 w-px bg-border" />
                            <span className="absolute top-0 h-2 rounded bg-primary/60" style={val >= 0 ? { left: '50%', width: `${(val / 3) * 50}%` } : { right: '50%', width: `${(-val / 3) * 50}%` }} />
                          </span>
                          <span className="text-right tabular-nums">{val.toFixed(1)}</span>
                        </li>
                      )
                    })}
                  </ul>
                </CardContent>
              </Card>
            ))}
          </div>
        </Section>
      )}
    </>
  )
}
