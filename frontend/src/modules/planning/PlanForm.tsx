import { useEffect, useRef, useState } from 'react'
import { useUnsaved } from '@/lib/useUnsaved'
import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react'
import { api } from '@/lib/api'
import { arr, list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { InlineError } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field, Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Card, CardContent } from '@/components/ui/card'

interface Goal { id: string; text: string }
interface Hyp { id: string; goal_id: string; text: string }
interface Q { id: string; text: string; type: string; options: string[]; goal_ids: string[]; block: string; rest: Loose }
interface Plan {
  title: string
  version: string
  goals: Goal[]
  hypotheses: Hyp[]
  sample: { target_segments: string[]; recruitment_channels: string[]; planned_forms: string; planned_interviews: string; age_restriction: string; consent: string; rest: Loose }
  questions: Q[]
  rest: Loose
}

const Q_TYPES = [
  { value: 'open', label: 'Відкрите' },
  { value: 'single', label: 'Один варіант' },
  { value: 'multi', label: 'Кілька варіантів' },
  { value: 'scale', label: 'Шкала' },
]
const BLOCKS = [
  { value: 'form', label: 'Анкета (форма)' },
  { value: 'interview', label: 'Гайд інтерв’ю' },
]

function fromRaw(raw: unknown): Plan {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Loose
  const sp = (pick<Loose>(r, 'sample_plan') ?? {}) as Loose
  const { title, version, goals, hypotheses, sample_plan, questions, ...rest } = r
  void title; void version; void goals; void hypotheses; void sample_plan; void questions
  const { target_segments, recruitment_channels, planned_forms, planned_interviews, age_restriction, consent, ...spRest } = sp
  void target_segments; void recruitment_channels; void planned_forms; void planned_interviews; void age_restriction; void consent
  return {
    title: str(r, 'title') ?? '',
    version: str(r, 'version') ?? '',
    goals: list<Loose>(r, 'goals').map((g, i) => ({ id: str(g, 'id') ?? `G${i + 1}`, text: textOf(g) })),
    hypotheses: list<Loose>(r, 'hypotheses').map((h, i) => ({ id: str(h, 'id') ?? `H${i + 1}`, goal_id: str(h, 'goal_id') ?? '', text: str(h, 'text') ?? textOf(h) })),
    sample: {
      target_segments: arr<unknown>(sp, 'target_segments').map(textOf),
      recruitment_channels: arr<unknown>(sp, 'recruitment_channels').map(textOf),
      planned_forms: String(num(sp, 'planned_forms') ?? ''),
      planned_interviews: String(num(sp, 'planned_interviews') ?? ''),
      age_restriction: str(sp, 'age_restriction') ?? '',
      consent: str(sp, 'consent') ?? '',
      rest: spRest,
    },
    questions: list<Loose>(r, 'questions').map((q, i) => {
      const { id, text, type, options, goal_ids, block, ...qrest } = q
      void id; void text; void type; void options; void goal_ids; void block
      return {
        id: str(q, 'id') ?? `Q${i + 1}`,
        text: str(q, 'text') ?? '',
        type: str(q, 'type') ?? 'open',
        options: arr<unknown>(q, 'options').map(textOf),
        goal_ids: arr<unknown>(q, 'goal_ids').map(textOf),
        block: str(q, 'block') ?? 'form',
        rest: qrest,
      }
    }),
    rest,
  }
}

function toRaw(p: Plan): Loose {
  const n = (v: string) => (v.trim() === '' ? undefined : Number(v))
  return {
    ...p.rest,
    title: p.title,
    version: p.version || undefined,
    goals: p.goals.filter((g) => g.text.trim()),
    hypotheses: p.hypotheses.filter((h) => h.text.trim()),
    sample_plan: {
      ...p.sample.rest,
      target_segments: clean(p.sample.target_segments),
      recruitment_channels: clean(p.sample.recruitment_channels),
      planned_forms: n(p.sample.planned_forms),
      planned_interviews: n(p.sample.planned_interviews),
      age_restriction: p.sample.age_restriction || undefined,
      consent: p.sample.consent || undefined,
    },
    questions: p.questions
      .filter((q) => q.text.trim())
      .map((q) => ({ ...q.rest, id: q.id, text: q.text, type: q.type, options: q.type === 'open' ? undefined : clean(q.options), goal_ids: q.goal_ids, block: q.block })),
  }
}

function nextId(prefix: string, ids: string[]) {
  let i = ids.length + 1
  while (ids.includes(`${prefix}${i}`)) i++
  return `${prefix}${i}`
}

/** Під час набору рядки не чіпаємо: обрізання пробілів тут не дає ввести два слова. Чистимо в toRaw. */
const lines = (s: string) => s.split('\n')
const clean = (xs: string[]) => xs.map((x) => x.trim()).filter(Boolean)

/** Повноцінний редактор плану без JSON. JSON лишається в згорнутому блоці «для досвідчених». */
export function PlanForm({ projectId, plan, canEdit, onSaved }: { projectId: string; plan: unknown; canEdit: boolean; onSaved: (msg: string) => void }) {
  const [p, setP] = useState<Plan>(() => fromRaw(plan))
  const [dirty, setDirty] = useState(false)
  const [error, setError] = useState<string>()
  const [pending, setPending] = useState(false)
  const [stale, setStale] = useState(false)
  const base = useRef(JSON.stringify(plan))
  useUnsaved(dirty)
  const takeServer = () => {
    setP(fromRaw(plan))
    setDirty(false)
    setStale(false)
  }
  // План міг змінитися з інших вкладок (заміна тексту питання, відновлення версії). Незбережені правки не затираємо мовчки.
  useEffect(() => {
    const next = JSON.stringify(plan)
    if (next === base.current) return
    base.current = next
    if (dirty) setStale(true)
    else takeServer()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plan])
  const upd = (f: (x: Plan) => Plan) => {
    setP((x) => f(structuredClone(x)))
    setDirty(true)
  }
  async function save() {
    setPending(true)
    setError(undefined)
    try {
      await api.savePlan(projectId, toRaw(p))
      setDirty(false)
      setStale(false)
      onSaved('План збережено як нову версію. Запусти аудит повторно, щоб перевірити зміни.')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  const dis = !canEdit
  const goalIds = p.goals.map((g) => g.id)

  return (
    <div className="flex flex-col gap-2">
      <Section title="Назва і цілі" id="plan-goals-h">
        <div className="flex flex-col gap-3">
          <Field label="Назва дослідження" htmlFor="pl-title">
            <Input id="pl-title" value={p.title} disabled={dis} onChange={(e) => upd((x) => ((x.title = e.target.value), x))} />
          </Field>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-medium">Цілі дослідження</legend>
            {p.goals.map((g, i) => (
              <div key={i} className="flex items-start gap-2">
                <Input aria-label={`Код цілі ${i + 1}`} value={g.id} disabled={dis} className="w-20 font-mono" onChange={(e) =>
                    upd((x) => {
                      // Код цілі — це посилання: разом із ним оновлюємо гіпотези й питання.
                      const old = x.goals[i].id
                      const id = e.target.value
                      const shared = x.goals.some((y, j) => j !== i && y.id === old)
                      x.goals[i].id = id
                      if (!shared) {
                        x.hypotheses.forEach((h) => h.goal_id === old && (h.goal_id = id))
                        x.questions.forEach((q) => (q.goal_ids = q.goal_ids.map((y) => (y === old ? id : y))))
                      }
                      return x
                    })
                  } />
                <Textarea aria-label={`Текст цілі ${g.id}`} value={g.text} disabled={dis} className="min-h-[40px] flex-1" onChange={(e) => upd((x) => ((x.goals[i].text = e.target.value), x))} />
                {canEdit && (
                  <Button variant="ghost" size="icon" aria-label={`Видалити ціль ${g.id}`} onClick={() => upd((x) => (x.goals.splice(i, 1), x))}>
                    <Trash2 aria-hidden />
                  </Button>
                )}
              </div>
            ))}
            {canEdit && (
              <Button variant="outline" size="sm" className="w-fit" onClick={() => upd((x) => (x.goals.push({ id: nextId('G', goalIds), text: '' }), x))}>
                Додати ціль
              </Button>
            )}
          </fieldset>
        </div>
      </Section>

      <Section title="Гіпотези команди" description="Записуються до збору даних. Аналіз іде наосліп, порівняння — на екрані «Сигнали»." id="plan-hyps-h">
        <div className="flex flex-col gap-2">
          {p.hypotheses.map((h, i) => (
            <div key={i} className="flex flex-wrap items-start gap-2 md:flex-nowrap">
              <Input aria-label={`Код гіпотези ${i + 1}`} value={h.id} disabled={dis} className="w-20 font-mono" onChange={(e) => upd((x) => ((x.hypotheses[i].id = e.target.value), x))} />
              <div className="w-40">
                <Select
                  value={h.goal_id}
                  disabled={dis}
                  onValueChange={(v) => upd((x) => ((x.hypotheses[i].goal_id = v), x))}
                  options={goalIds.map((g) => ({ value: g, label: `ціль ${g}` }))}
                  placeholder="Ціль…"
                  ariaLabel={`Ціль гіпотези ${h.id}`}
                />
              </div>
              <Textarea aria-label={`Текст гіпотези ${h.id}`} value={h.text} disabled={dis} className="min-h-[40px] flex-1" onChange={(e) => upd((x) => ((x.hypotheses[i].text = e.target.value), x))} />
              {canEdit && (
                <Button variant="ghost" size="icon" aria-label={`Видалити гіпотезу ${h.id}`} onClick={() => upd((x) => (x.hypotheses.splice(i, 1), x))}>
                  <Trash2 aria-hidden />
                </Button>
              )}
            </div>
          ))}
          {canEdit && (
            <Button variant="outline" size="sm" className="w-fit" onClick={() => upd((x) => (x.hypotheses.push({ id: nextId('H', x.hypotheses.map((h) => h.id)), goal_id: goalIds[0] ?? '', text: '' }), x))}>
              Додати гіпотезу
            </Button>
          )}
        </div>
      </Section>

      <Section title="План вибірки" id="plan-sample-h">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Цільові сегменти" htmlFor="pl-seg" hint="Один сегмент на рядок.">
            <Textarea id="pl-seg" value={p.sample.target_segments.join('\n')} disabled={dis} onChange={(e) => upd((x) => ((x.sample.target_segments = lines(e.target.value)), x))} />
          </Field>
          <Field label="Канали рекрутингу" htmlFor="pl-ch" hint="Один канал на рядок.">
            <Textarea id="pl-ch" value={p.sample.recruitment_channels.join('\n')} disabled={dis} onChange={(e) => upd((x) => ((x.sample.recruitment_channels = lines(e.target.value)), x))} />
          </Field>
          <Field label="Заплановано анкет" htmlFor="pl-nf">
            <Input id="pl-nf" type="number" min={0} value={p.sample.planned_forms} disabled={dis} onChange={(e) => upd((x) => ((x.sample.planned_forms = e.target.value), x))} />
          </Field>
          <Field label="Заплановано інтерв’ю" htmlFor="pl-ni">
            <Input id="pl-ni" type="number" min={0} value={p.sample.planned_interviews} disabled={dis} onChange={(e) => upd((x) => ((x.sample.planned_interviews = e.target.value), x))} />
          </Field>
          <Field label="Віковий ценз" htmlFor="pl-age">
            <Input id="pl-age" value={p.sample.age_restriction} disabled={dis} onChange={(e) => upd((x) => ((x.sample.age_restriction = e.target.value), x))} />
          </Field>
          <Field label="Згода на обробку" htmlFor="pl-consent">
            <Input id="pl-consent" value={p.sample.consent} disabled={dis} onChange={(e) => upd((x) => ((x.sample.consent = e.target.value), x))} />
          </Field>
        </div>
      </Section>

      <Section title={`Питання (${p.questions.length})`} description="Порядок тут — порядок в анкеті й гайді. Кожне питання прив’яжи хоча б до однієї цілі: аудит покаже «осиротілі» питання." id="plan-q-h">
        <ol className="flex flex-col gap-3">
          {p.questions.map((q, i) => (
            <li key={i}>
              <Card>
                <CardContent className="flex flex-col gap-3 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="w-6 text-sm tabular-nums text-muted-foreground">{i + 1}.</span>
                    <Input aria-label={`Код питання ${i + 1}`} value={q.id} disabled={dis} className="w-20 font-mono" onChange={(e) => upd((x) => ((x.questions[i].id = e.target.value), x))} />
                    <div className="w-44">
                      <Select value={q.block} disabled={dis} onValueChange={(v) => upd((x) => ((x.questions[i].block = v), x))} options={BLOCKS} ariaLabel={`Блок питання ${q.id}`} />
                    </div>
                    <div className="w-44">
                      <Select value={q.type} disabled={dis} onValueChange={(v) => upd((x) => ((x.questions[i].type = v), x))} options={Q_TYPES} ariaLabel={`Тип питання ${q.id}`} />
                    </div>
                    {canEdit && (
                      <div className="ml-auto flex gap-1">
                        <Button variant="ghost" size="icon" aria-label={`Перемістити ${q.id} вище`} disabled={i === 0} onClick={() => upd((x) => ([x.questions[i - 1], x.questions[i]] = [x.questions[i], x.questions[i - 1]], x))}>
                          <ArrowUp aria-hidden />
                        </Button>
                        <Button variant="ghost" size="icon" aria-label={`Перемістити ${q.id} нижче`} disabled={i === p.questions.length - 1} onClick={() => upd((x) => ([x.questions[i + 1], x.questions[i]] = [x.questions[i], x.questions[i + 1]], x))}>
                          <ArrowDown aria-hidden />
                        </Button>
                        <Button variant="ghost" size="icon" aria-label={`Видалити питання ${q.id}`} onClick={() => upd((x) => (x.questions.splice(i, 1), x))}>
                          <Trash2 aria-hidden />
                        </Button>
                      </div>
                    )}
                  </div>
                  <Textarea aria-label={`Текст питання ${q.id}`} value={q.text} disabled={dis} className="min-h-[50px]" onChange={(e) => upd((x) => ((x.questions[i].text = e.target.value), x))} />
                  {q.type !== 'open' && (
                    <Field label="Варіанти відповіді" htmlFor={`opt-${i}`} hint="Один варіант на рядок. Додай «інше» і «важко сказати», якщо доречно.">
                      <Textarea id={`opt-${i}`} value={q.options.join('\n')} disabled={dis} className="min-h-[60px]" onChange={(e) => upd((x) => ((x.questions[i].options = lines(e.target.value)), x))} />
                    </Field>
                  )}
                  <fieldset className="flex flex-wrap items-center gap-3 text-sm">
                    <legend className="sr-only">Цілі питання {q.id}</legend>
                    <span className="text-muted-foreground">Цілі:</span>
                    {goalIds.length === 0 && <span className="text-muted-foreground">спершу додай цілі</span>}
                    {goalIds.map((g) => (
                      <Label key={g} className="flex items-center gap-1.5 font-normal">
                        <input
                          type="checkbox"
                          className="size-4 accent-[var(--primary)]"
                          disabled={dis}
                          checked={q.goal_ids.includes(g)}
                          onChange={(e) => upd((x) => ((x.questions[i].goal_ids = e.target.checked ? [...x.questions[i].goal_ids, g] : x.questions[i].goal_ids.filter((y) => y !== g)), x))}
                        />
                        {g}
                      </Label>
                    ))}
                  </fieldset>
                </CardContent>
              </Card>
            </li>
          ))}
        </ol>
        {canEdit && (
          <Button
            variant="outline"
            size="sm"
            className="mt-3"
            onClick={() => upd((x) => (x.questions.push({ id: nextId('Q', x.questions.map((q) => q.id)), text: '', type: 'open', options: [], goal_ids: [], block: 'form', rest: {} }), x))}
          >
            Додати питання
          </Button>
        )}
      </Section>

      {canEdit && (
        <div className="sticky bottom-0 z-10 -mx-2 flex flex-wrap items-center gap-3 border-t border-border bg-background px-2 py-3">
          <Button onClick={save} disabled={pending || !dirty}>
            {pending ? 'Зберігаємо…' : 'Зберегти план'}
          </Button>
          {dirty ? <span className="text-sm text-muted-foreground">Є незбережені зміни.</span> : <span className="text-sm text-muted-foreground">Змін немає.</span>}
          <InlineError message={error} />
          {stale && (
            <p role="alert" className="w-full text-sm">
              План тим часом змінився на іншій вкладці. Збереження перезапише ті зміни.{' '}
              <button type="button" className="cursor-pointer font-bold underline" onClick={takeServer}>
                Взяти нову версію, мої правки відкинути
              </button>
            </p>
          )}
        </div>
      )}
    </div>
  )
}
