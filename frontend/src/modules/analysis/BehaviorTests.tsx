import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { api } from '@/lib/api'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { pick, str } from '@/lib/utils'
import type { Signal } from './model'

const KINDS = { experience: 'досвід', cause: 'причина', future: 'майбутнє' }
const pct = (v: number) => `${Math.round(v * 1000) / 10}%`

/** Вид твердження, стеля рівня і перевірки поведінкою. Пройдено чи ні, рахує сервер за порогом, записаним до тесту. */
export function BehaviorTests({ s, onChanged }: { s: Signal; onChanged?: () => void }) {
  const { id, canEdit } = useProject()
  const [plan, setPlan] = useState(false)
  const [result, setResult] = useState<Loose | null>(null)
  const raw = s.raw
  const tests = (raw.tests ?? []) as Loose[]
  const ceiling = raw.ceiling as Loose | null
  const margin = raw.margin as Loose | null
  const who = raw.audience as Loose | null
  return (
    <div className="flex flex-col gap-3 text-sm">
      <dl className="grid gap-x-6 gap-y-2 md:grid-cols-2">
        {str(raw, 'kind_label') && (
          <div>
            <dt className="inline font-medium">Про що твердження: </dt>
            <dd className="inline text-muted-foreground">
              {canEdit ? (
                <select aria-label="Про що твердження" className="rounded border border-input bg-background px-1" value={str(raw, 'claim_kind')} onChange={(e) => api.signalKind(id, raw.id, e.target.value).then(() => onChanged?.())}>
                  {Object.entries(KINDS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              ) : (
                str(raw, 'kind_label')
              )}
            </dd>
          </div>
        )}
        {ceiling && (
          <div>
            <dt className="inline font-medium">Вище за «{ceiling.label}» не підняти: </dt>
            <dd className="inline text-muted-foreground">{ceiling.reason}</dd>
          </div>
        )}
        {margin && (
          <div>
            <dt className="inline font-medium">Запас міцності: </dt>
            <dd className="inline text-muted-foreground">
              рівень впаде, якщо прибрати {margin.people} з {margin.of} людей
            </dd>
          </div>
        )}
        {who && (
          <div>
            <dt className="inline font-medium">Хто це каже: </dt>
            <dd className="inline text-muted-foreground">
              {who.own} знали бренд, {who.strangers} не знали{who.unknown ? `, ${who.unknown} невідомо` : ''}
              {raw.own_only && '. Незнайомих немає, тому вище «сигналу» не підніметься'}
            </dd>
          </div>
        )}
      </dl>
      {tests.length > 0 && (
        <ul className="flex flex-col gap-2">
          {tests.map((t) => (
            <li key={t.id} className="border-t border-border pt-2">
              <span className="font-medium">{t.rung_label}: </span>
              {t.what}. Провал нижче {pct(t.p0)}
              {t.p1 ? `, успіх від ${pct(t.p1)}` : ''}. {t.seen ? `${t.did} з ${t.seen}, ` : ''}
              {t.outcome_label}. {t.note && <span className="text-muted-foreground">{t.note} </span>}
              {canEdit && (
                <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => setResult(t)}>
                  {t.seen ? 'Виправити результат' : 'Записати результат'}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canEdit && (
        <Button size="sm" variant="outline" className="w-fit" onClick={() => setPlan(true)}>
          Запланувати перевірку поведінкою
        </Button>
      )}
      {plan && <PlanTest id={id} s={s} onClose={() => setPlan(false)} onDone={() => onChanged?.()} />}
      {result && <Result id={id} t={result} onClose={() => setResult(null)} onDone={() => onChanged?.()} />}
    </div>
  )
}

const share = (v: string) => Number(v.replace(',', '.')) / 100

function PlanTest({ id, s, onClose, onDone }: { id: string; s: Signal; onClose: () => void; onDone: () => void }) {
  const q = useApi(() => api.signals(id), [id])
  const rungs = (pick<Loose>((q.data ?? {}) as Loose, 'rungs') ?? {}) as Record<string, string>
  const [f, setF] = useState({ rung: '5', what: '', p0: '', p1: '', planned: '', audience: '', one: false })
  const set = (k: Exclude<keyof typeof f, 'one'>) => (v: string) => setF({ ...f, [k]: v })
  const field = (k: 'what' | 'p0' | 'p1' | 'planned', label: string, hint?: string) => (
    <Field label={label} htmlFor={`bt-${k}`} hint={hint}>
      <Input id={`bt-${k}`} value={f[k]} onChange={(e) => set(k)(e.target.value)} />
    </Field>
  )
  return (
    <ConfirmDialog
      title={`Перевірка поведінкою для ${s.id}`}
      description="Поріг записують до тесту. Потім лише кількість: скільки побачили й скільки зробили. Чи пройдено, порахує система."
      confirmLabel="Записати"
      onConfirm={async () => {
        if (!f.what.trim() || !(share(f.p0) > 0) || !(share(f.p1) > share(f.p0))) throw new Error('Опиши, що покажете, запиши поріг провалу і більшу частку, на яку сподіваєтесь')
        await api.planTest(id, {
          claim: s.description ?? s.title, rung: Number(f.rung), what: f.what.trim(), p0: share(f.p0), p1: share(f.p1), planned: f.planned ? Number(f.planned) : null, audience: f.audience, one_detail: f.one,
        })
        onDone()
      }}
      onClose={onClose}
    >
      <Field label="Що людина має зробити" htmlFor="bt-rung">
        <Select id="bt-rung" value={f.rung} onValueChange={set('rung')} options={Object.entries(rungs).filter(([k]) => Number(k) >= 3).map(([value, label]) => ({ value, label }))} />
      </Field>
      {field('what', 'Що й де покажете')}
      <div className="grid gap-3 sm:grid-cols-3">
        {field('p0', 'Провал нижче, %')}
        {field('p1', 'Успіх від, %')}
        {field('planned', 'Скільком людям', 'Порожньо — порахує система. Менше за потрібне записати не вийде.')}
      </div>
      <Field label="Кому" htmlFor="bt-who">
        <Select id="bt-who" value={f.audience || 'any'} onValueChange={(v) => set('audience')(v === 'any' ? '' : v)} options={[{ value: 'any', label: 'усім' }, { value: 'strangers', label: 'тим, хто не знає бренд' }, { value: 'own', label: 'своїй аудиторії' }]} />
      </Field>
      {s.raw.claim_kind === 'cause' && (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-0.5" checked={f.one} onChange={(e) => setF({ ...f, one: e.target.checked })} />
          Речі різняться лише однією деталлю. Без цього дослід не підніме твердження про причину.
        </label>
      )}
    </ConfirmDialog>
  )
}

function Result({ id, t, onClose, onDone }: { id: string; t: Loose; onClose: () => void; onDone: () => void }) {
  const [seen, setSeen] = useState(String(t.seen ?? ''))
  const [did, setDid] = useState(String(t.did ?? ''))
  const [note, setNote] = useState('')
  return (
    <ConfirmDialog
      title="Результат перевірки"
      description={`${t.what}. Провал нижче ${pct(t.p0)}.`}
      confirmLabel="Записати"
      onConfirm={async () => {
        await api.testResult(id, t.id, { seen: Number(seen), did: Number(did), note })
        onDone()
      }}
      onClose={onClose}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Скільки побачили" htmlFor="br-seen">
          <Input id="br-seen" type="number" min={1} value={seen} onChange={(e) => setSeen(e.target.value)} />
        </Field>
        <Field label="Скільки зробили" htmlFor="br-did">
          <Input id="br-did" type="number" min={0} value={did} onChange={(e) => setDid(e.target.value)} />
        </Field>
      </div>
      <Field label="Примітка" htmlFor="br-note">
        <Input id="br-note" value={note} onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ConfirmDialog>
  )
}
