import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { More, Said, share } from '../bits'
import type { BlockProps } from './kit'
import { H, Loaded, Pick, Quiet, Table, useBlock, useDo } from './kit'

const weeks = (n: number) => `${Math.round(n)} ${plural(Math.round(n), 'тиждень', 'тижні', 'тижнів')}`
const list = (xs: Loose[]) => xs.map((x) => x.name).join(', ')

/** Що продалося. Спершу висновок: чого забракло, що закінчиться, що не пішло. Таблиця нижче. */
export function Sales({ topic }: BlockProps) {
  const { api, q, take } = useBlock('/collection/sales')
  const all = useBlock('/collection')
  const { run, Err } = useDo(() => all.q.reload())
  return (
    <Loaded q={q}>
      {(d) => {
        const p: Loose[] = d.positions
        const gone = p.filter((x) => x.sold_out)
        const short = p.filter((x) => x.short)
        const weak = p.filter((x) => x.weak)
        const cut = p.filter((x) => x.full_share !== null && x.full_share < 0.5)
        return (
          <div className="flex flex-col gap-8">
            {!d.snapshot ? (
              <p className="text-lg">Продажів ще немає. Завантажте таблицю: назва, продано, залишок. Імена й телефони покупців Сонар відкидає.</p>
            ) : (
              <>
                <ul className="flex flex-col gap-2 text-lg">
                  {gone.map((x) => (
                    <li key={x.name}>
                      {x.name}: розпродано{x.weeks ? ` за ${weeks(x.weeks)}` : ''}.{x.demand ? ` Могли б продати близько ${x.demand}, а не ${x.sold}.` : ' Скільки забракло, видно, лише коли відомо, за скільки тижнів розійшлося.'}
                    </li>
                  ))}
                  {short.length > 0 && <li>Закінчаться раніше, ніж пошиють нову партію: {list(short)}.</li>}
                  {weak.length > 0 && <li>За вашим правилом ({d.rule}) слабкі: {list(weak)}.</li>}
                  {cut.length > 0 && <li>Більше половини продали зі знижкою: {list(cut)}. Знижка показує, що річ дешева, а не що вона потрібна.</li>}
                </ul>
                {!d.rule && <Quiet>Правила «що таке слабка річ» ще немає. Краще записати його до того, як дивитися на числа.</Quiet>}
                <Table
                  caption="Продажі за позиціями"
                  head={['Річ', 'Продано', 'Лишилося', 'Продано з партії', 'Вистачить на', 'Що далі']}
                  rows={p.map((x) => [
                    x.name,
                    x.sold,
                    x.stock,
                    x.share === null ? '—' : share(x.share),
                    x.sold_out ? 'розпродано' : x.weeks_left === null ? '—' : x.weeks_left < 1 ? 'менше тижня' : weeks(x.weeks_left),
                    x.item_id && take ? (
                      <Pick
                        key="a"
                        hideLabel
                        label={`Що далі: ${x.name}`}
                        value={x.after}
                        options={[['', 'ще не вирішили'], ...Object.entries((all.q.data?.after ?? {}) as Record<string, string>)]}
                        onChange={(after) => run(() => api.patch(`/collection/items/${x.item_id}`, { after }).then(q.reload))}
                      />
                    ) : (
                      (all.q.data?.after?.[x.after] ?? '—')
                    ),
                  ])}
                />
                <Err />
                {d.snapshot.repeat !== null && d.snapshot.buyers > 0 && (
                  <p>
                    Повернулися {d.snapshot.repeat} з {d.snapshot.buyers} покупців. Це найчесніша оцінка бренду.
                  </p>
                )}
                {d.snapshot.asked_for && (
                  <p>
                    Просили те, чого немає: {d.snapshot.asked_for}
                  </p>
                )}
              </>
            )}
            {take && !topic && <Upload onDone={q.setData} />}
            {d.history.length > 1 && !topic && (
              <More title="Попередні таблиці">
                <ul className="flex flex-col gap-1">
                  {d.history.map((h: Loose) => (
                    <li key={h.id}>
                      {new Date(h.day).toLocaleDateString('uk-UA')}: продано {h.sold}{' '}
                      {take && (
                        <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => run(() => api.del(`/collection/sales/${h.id}`).then(q.setData))}>
                          прибрати
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </More>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

const today = () => new Date().toLocaleDateString('sv-SE')

function Upload({ onDone }: { onDone: (v: Loose) => void }) {
  const { api } = useBlock('/collection/sales')
  const { run, busy, Err } = useDo()
  const [file, setFile] = useState<File | null>(null)
  const [f, setF] = useState<Record<string, string>>({ day: today(), season_weeks: '', buyers: '', repeat: '', asked_for: '' })
  const [done, setDone] = useState<Loose | null>(null)
  const set = (k: string, v: string) => setF({ ...f, [k]: v })
  return (
    <form
      className="flex max-w-2xl flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (file)
          void run(() =>
            api.file<Loose>('/collection/sales', file, f).then((v) => {
              setDone(v.import)
              onDone(v)
            }),
          )
      }}
    >
      <H>Додати таблицю</H>
      <input type="file" accept=".csv,.xlsx" aria-label="Таблиця продажів" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flex flex-col gap-2">
          Станом на
          <Input type="date" value={f.day} onChange={(e) => set('day', e.target.value)} />
        </label>
        <label className="flex flex-col gap-2">
          Скільки тижнів триває сезон
          <Input inputMode="numeric" value={f.season_weeks} onChange={(e) => set('season_weeks', e.target.value)} />
        </label>
        <label className="flex flex-col gap-2">
          Скільки було покупців
          <Input inputMode="numeric" value={f.buyers} onChange={(e) => set('buyers', e.target.value)} />
        </label>
        <label className="flex flex-col gap-2">
          Скільки з них купили ще раз
          <Input inputMode="numeric" value={f.repeat} onChange={(e) => set('repeat', e.target.value)} />
        </label>
      </div>
      <label className="flex flex-col gap-2">
        Що питали, а у вас цього немає
        <Textarea rows={2} value={f.asked_for} onChange={(e) => set('asked_for', e.target.value)} />
      </label>
      <Button type="submit" variant="outline" className="w-fit" disabled={busy || !file}>
        Завантажити
      </Button>
      <Err />
      {done && (
        <p role="status">
          Прочитано рядків: {done.rows}.{done.skipped > 0 && ` Пропущено: ${done.skipped}.`}
          {done.dropped_columns.length > 0 && ` Не взяли стовпчики з даними людей: ${done.dropped_columns.join(', ')}.`}
          {done.unknown.length > 0 && ` Немає в колекції: ${done.unknown.join(', ')}.`}
        </p>
      )}
    </form>
  )
}

/** Прогнози поруч із тим, що сталося. */
export function Accuracy() {
  const { api, q, take } = useBlock('/journey/forecasts')
  const sales = useBlock('/collection/sales')
  const { run, Err } = useDo(q.reload)
  return (
    <Loaded q={q}>
      {(d) => {
        const a = d.accuracy
        const open = d.items.filter((x: Loose) => x.came_true === null)
        const shut = d.items.filter((x: Loose) => x.came_true !== null)
        const kept = sales.q.data?.kept
        return (
          <div className="flex flex-col gap-8">
            {!d.items.length && <p className="text-lg">Прогнозів ви ще не робили.</p>}
            {a?.verdict && <p className="text-lg">{a.verdict}</p>}
            {a?.people?.length > 0 && <Table caption="Хто як вгадує" head={['Хто', 'Перевірено', 'Збулося']} rows={a.people.map((x: Loose) => [x.who, x.checked, x.true])} />}
            {open.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Ще не знаємо, чи збулося</H>
                {open.map((x: Loose) => (
                  <Outcome key={x.id} x={x} take={take} onSave={(came_true, happened) => run(() => api.post(`/journey/forecasts/${x.id}`, { came_true, happened }))} />
                ))}
                <Err />
              </section>
            )}
            {shut.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Що сталося</H>
                {shut.map((x: Loose) => (
                  <div key={x.id} className="border-t border-border pt-4">
                    <p>
                      {x.statement} <b>{x.came_true ? 'Збулося.' : 'Не збулося.'}</b>
                    </p>
                    <Quiet>
                      {x.who}: {share(x.probability)}. {x.happened}
                    </Quiet>
                  </div>
                ))}
              </section>
            )}
            {kept && (
              <p>
                З тих, хто обіцяв купити, купили {share(kept.share)} (насправді десь від {share(kept.low)} до {share(kept.high)}). Наступного разу множте «куплю» на це число, а не на чуже.
              </p>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

function Outcome({ x, take, onSave }: { x: Loose; take: boolean; onSave: (yes: boolean, what: string) => void }) {
  const [what, setWhat] = useState('')
  return (
    <div className="flex flex-col gap-3 border-t border-border pt-4">
      <p>{x.statement}</p>
      <Quiet>
        {x.who}: {share(x.probability)}
      </Quiet>
      {take && (
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex min-w-60 flex-1 flex-col gap-2">
            Що сталося насправді
            <Input value={what} onChange={(e) => setWhat(e.target.value)} />
          </label>
          <Button variant="outline" onClick={() => onSave(true, what)}>
            Збулося
          </Button>
          <Button variant="outline" onClick={() => onSave(false, what)}>
            Не збулося
          </Button>
        </div>
      )}
    </div>
  )
}

/** Відгуки й запити після продажів. */
export function Reviews() {
  const { q } = useBlock('/collection/sales')
  const people = useBlock('/themes')
  return (
    <Loaded q={q}>
      {(d) => {
        const themes: Loose[] = Array.isArray(people.q.data) ? people.q.data : (people.q.data?.themes ?? [])
        return (
          <div className="flex flex-col gap-6">
            {d.snapshot?.asked_for ? <p className="text-lg">Просили те, чого немає: {d.snapshot.asked_for}</p> : <p>Запитів ще не записано. Їх додають разом із таблицею продажів.</p>}
            {[...themes].sort((a, b) => b.n_respondents - a.n_respondents).slice(0, 3).map((t) => (
              <More key={t.key} title={t.name}>
                {(t.evidence ?? []).slice(0, 3).map((x: Loose, i: number) => (
                  <Said key={i} quote={x.quote} who={x.respondent} />
                ))}
              </More>
            ))}
            <Quiet>Пишуть здебільшого дуже задоволені й дуже незадоволені. З відгуків видно, що болить, але не скільком.</Quiet>
          </div>
        )
      }}
    </Loaded>
  )
}
