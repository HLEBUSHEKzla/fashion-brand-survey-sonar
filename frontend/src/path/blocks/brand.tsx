import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import type { PathApi } from '../api'
import { Grow, ModelButton, More, Said } from '../bits'
import type { SheetRow } from '../types'
import { H, Loaded, Pick, Quiet, Table, useBlock, useDo } from './kit'
import { Soon } from './soon'

const people = (n: number) => `${n} ${plural(n, 'людина', 'людини', 'людей')}`

/** Два-три варіанти «чому саме ми» з відповідей людей. У кожного видно, від чого відмовляємось. */
export function Propositions() {
  const { api, q, take } = useBlock('/book/propositions')
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.variants.length && <Soon of="propositions">{d.possible ? 'Сонар складе два-три варіанти з того, що сказали люди.' : 'Варіанти складаються з висновків про людей. Спершу треба розібрати відповіді.'}</Soon>}
          {d.variants.map((v: Loose, i: number) => (
            <article key={i} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
              <p className="font-serif text-2xl">{v.text}</p>
              {v.gives_up && <p>Відмовляємось від: {v.gives_up}</p>}
              {v.rival && <p>Поруч уже стоїть {v.rival}</p>}
              <Quiet>За це {v.for.length ? `говорять ${people(Math.max(...v.for.map((x: Loose) => x.people)))}` : 'ще ніхто не сказав'}</Quiet>
              {v.quotes_for.length + v.quotes_against.length > 0 && (
                <More title="Що сказали">
                  {v.quotes_for.map((x: Loose, k: number) => (
                    <Said key={k} quote={x.quote} who={x.respondent} />
                  ))}
                  {v.quotes_against.length > 0 && <p className="font-bold">І протилежне</p>}
                  {v.quotes_against.map((x: Loose, k: number) => (
                    <Said key={k} quote={x.quote} who={x.respondent} />
                  ))}
                </More>
              )}
            </article>
          ))}
          {take && d.possible && (
            <ModelButton price={d.price} doing="Складає варіанти з висновків і заперечень людей та вказує, від кого кожен відмовляється." run={() => api.post('/book/propositions').then(q.reload)}>
              {d.variants.length ? 'Скласти інші варіанти' : 'Скласти варіанти'}
            </ModelButton>
          )}
        </div>
      )}
    </Loaded>
  )
}

/** Від болю до обіцянки: бренд від середини назовні. */
export function Circle() {
  const { q } = useBlock('/book/platform')
  return (
    <Loaded q={q}>
      {(d) =>
        !d.circle.length ? (
          <Soon of="circle">З’явиться, коли ви домовитеся про місію, цінності й пропозицію.</Soon>
        ) : (
          <ol className="flex flex-col gap-4">
            {d.circle.map((x: Loose) => (
              <li key={x.name} className="border-t border-border pt-4">
                <Quiet>{x.name}</Quiet>
                <p className="text-lg">{x.text}</p>
              </li>
            ))}
          </ol>
        )
      }
    </Loaded>
  )
}

/** Перевірка тексту: уривок, правило, пояснення. Якщо правила немає, так і сказано. */
export function CheckText() {
  const { api, q, take } = useBlock('/book/checks')
  const [text, setText] = useState('')
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.rules.length ? (
            <Soon of="check">Спершу домовтеся про цінності, межі й те, як ви говорите. Без правил перевіряти немає з чим.</Soon>
          ) : (
            take && (
              <div className="flex flex-col gap-3">
                <label htmlFor="check-text" className="text-lg">
                  Встав підпис, опис речі або відповідь клієнтові
                </label>
                <Grow id="check-text" rows={5} value={text} onChange={(e) => setText(e.target.value)} />
                {text.trim().length > 2 && (
                  <ModelButton price={d.price} doing="Порівнює кожен уривок із вашими цінностями, межами й тоном." run={() => api.post('/book/checks', { text }).then(q.reload)}>
                    Перевірити
                  </ModelButton>
                )}
              </div>
            )
          )}
          {d.checks.map((c: Loose, i: number) => (
            <Checked key={c.id ?? i} c={c} />
          ))}
          {d.rules.length > 0 && (
            <More title={`Із чим порівнюємо: ${d.rules.length} ${plural(d.rules.length, 'правило', 'правила', 'правил')}`}>
              <ul className="list-disc pl-6">
                {d.rules.map((r: Loose) => (
                  <li key={r.id}>
                    {r.text} <span className="text-muted-foreground">({r.source})</span>
                  </li>
                ))}
              </ul>
            </More>
          )}
        </div>
      )}
    </Loaded>
  )
}

function Checked({ c }: { c: Loose }) {
  const found: Loose[] = c.findings
  return (
    <article className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
      <H>{found.length ? 'Є що виправити' : 'Порушень не знайдено'}</H>
      <More title="Текст">
        <p className="whitespace-pre-line">{c.text}</p>
      </More>
      {found.map((f, i) => (
        <div key={i} className="flex flex-col gap-1">
          <Said quote={f.excerpt} />
          <p>{f.why}</p>
          {f.instead && <p>Можна так: {f.instead}</p>}
          <Quiet>
            Правило: {f.rule.text} ({f.rule.source})
          </Quiet>
        </div>
      ))}
      {c.no_rule.length > 0 && <Quiet>Такого правила у вас немає, вирішуйте самі: {c.no_rule.join('; ')}</Quiet>}
      {c.unproven?.length > 0 && <p>Обіцяєте те, чого ще не перевірили: {c.unproven.map((u: Loose | string) => (typeof u === 'string' ? u : (u.text ?? u.word ?? u.excerpt))).join('; ')}</p>}
    </article>
  )
}

/** Назви: перевірки з посиланнями на реєстри, що почули люди, оцінки поодинці. */
export function Names() {
  const { api, q, take } = useBlock('/book/names')
  const { run, busy, Err } = useDo(q.reload)
  const [name, setName] = useState('')
  const [meaning, setMeaning] = useState('')
  return (
    <Loaded q={q}>
      {(d) => {
        const alive = d.names.filter((x: Loose) => x.status !== 'out')
        const out = d.names.filter((x: Loose) => x.status === 'out')
        return (
          <div className="flex flex-col gap-8">
            {!d.names.length && <Soon of="names">Варіантів ще немає. Вони з’являться з ваших відповідей на підготовці.</Soon>}
            {d.choice && <Choice c={d.choice} />}
            {alive.map((x: Loose) => (
              <NameCard key={x.id} x={x} d={d} take={take} run={run} api={api} />
            ))}
            <Err />
            {take && (
              <form
                className="grid max-w-2xl gap-3 sm:grid-cols-[1fr_2fr_auto]"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() => api.post('/book/names', { name, meaning })).then(() => {
                    setName('')
                    setMeaning('')
                  })
                }}
              >
                <Input aria-label="Нова назва" placeholder="Нова назва" value={name} onChange={(e) => setName(e.target.value)} />
                <Input aria-label="Що вона означає" placeholder="Що вона означає" value={meaning} onChange={(e) => setMeaning(e.target.value)} />
                <Button type="submit" variant="outline" disabled={busy || !name.trim()}>
                  Додати
                </Button>
              </form>
            )}
            {out.length > 0 && (
              <More fold title={`Викреслені (${out.length})`}>
                <ul className="flex flex-col gap-2">
                  {out.map((x: Loose) => (
                    <li key={x.id}>
                      {x.name}{' '}
                      {take && (
                        <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch(`/book/names/${x.id}`, { status: 'idea' }))}>
                          повернути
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

function Choice({ c }: { c: Loose }) {
  const rows = Object.entries(c.totals as Record<string, number>).sort((a, b) => b[1] - a[1])
  return (
    <section className="flex flex-col gap-2">
      <p className="text-lg">
        {c.winner ? (
          <>
            За вашими оцінками перша — <b>{c.winner}</b>
          </>
        ) : (
          <>Порівну: {c.tie.join(', ')}</>
        )}
        {c.shaky && '. Приберіть один критерій, і перемагає інша, тож сума ще нічого не вирішує'}.
      </p>
      <Table caption="Оцінки назв" head={['Назва', 'Сума балів']} rows={rows.map(([name, total]) => [name, Number(total.toFixed(1))])} />
    </section>
  )
}

function NameCard({ x, d, take, run, api }: { x: Loose; d: Loose; take: boolean; run: (p: () => Promise<unknown>) => Promise<unknown>; api: ReturnType<typeof useBlock>['api'] }) {
  const [words, setWords] = useState('')
  const [who, setWho] = useState('')
  const bad = Object.keys(d.checks).filter((k) => ['taken', 'risk'].includes(x.checks[k]?.result))
  const undone = Object.keys(d.checks).filter((k) => !x.checks[k])
  return (
    <article className="flex flex-col gap-4 border-t-2 border-foreground pt-4">
      <div className="flex flex-wrap items-baseline justify-between gap-4">
        <h2 className="font-serif text-3xl">{x.name}</h2>
        {take ? <Pick hideLabel label={`Статус назви ${x.name}`} value={x.status} options={Object.entries(d.statuses)} onChange={(status) => run(() => api.patch(`/book/names/${x.id}`, { status }))} /> : <span>{x.status_label}</span>}
      </div>
      {x.meaning && <p className="whitespace-pre-line">{x.meaning}</p>}
      <p>
        {bad.length ? `Є на що зважити: ${bad.map((k) => `${d.checks[k].title.toLowerCase()} — ${(x.checks[k].note || d.results[x.checks[k].result]).replace(/\.$/, '')}`).join('; ')}. ` : ''}
        {undone.length ? `Ще не перевірено: ${undone.map((k) => d.checks[k].title.toLowerCase()).join(', ')}.` : 'Усі перевірки зроблено.'}
      </p>
      {x.missing_classes?.length > 0 && <p>Знак не перевірено в класах {x.missing_classes.join(', ')}.</p>}
      {x.similar?.length > 0 && <p>Схоже звучить на {x.similar.map((s: Loose | string) => (typeof s === 'string' ? s : s.name)).join(', ')}.</p>}
      {x.heard.length > 0 && (
        <p>
          Почули {people(x.heard.length)}: {x.top_words.slice(0, 5).map((w: Loose) => `${w.word}${w.people > 1 ? ` (${w.people})` : ''}`).join(', ')}.
          {x.match && ` Те, що ви задумали, назвали ${x.match.k} з ${x.match.n}.`}
        </p>
      )}
      {take && (
        <>
          <More fold title="Перевірити цю назву">
            {Object.entries(d.checks as Record<string, Loose>).map(([k, c]) => (
              <NameCheck key={k} c={c} had={x.checks[k]} results={d.results} classes={d.classes} onSave={(b) => run(() => api.put(`/book/names/${x.id}/checks/${k}`, b))} />
            ))}
          </More>
          <More fold title="Записати, що почули люди">
            <Quiet>Скажіть назву вголос і запитайте: які три слова спали на думку? Без пояснень.</Quiet>
            <form
              className="grid gap-3 sm:grid-cols-[1fr_2fr_auto]"
              onSubmit={(e) => {
                e.preventDefault()
                void run(() => api.post(`/book/names/${x.id}/heard`, { who, words })).then(() => {
                  setWho('')
                  setWords('')
                })
              }}
            >
              <Input aria-label="Хто відповів" placeholder="Хто (без імені)" value={who} onChange={(e) => setWho(e.target.value)} />
              <Input aria-label="Слова" placeholder="Слова через кому" value={words} onChange={(e) => setWords(e.target.value)} />
              <Button type="submit" variant="outline" disabled={!words.trim()}>
                Додати
              </Button>
            </form>
          </More>
          {d.criteria.length > 0 && <Scores x={x} criteria={d.criteria} onSave={(points) => run(() => api.put(`/book/names/${x.id}/scores`, { points }))} />}
        </>
      )}
    </article>
  )
}

function NameCheck({ c, had, results, classes, onSave }: { c: Loose; had?: Loose; results: Record<string, string>; classes: number[]; onSave: (b: Loose) => void }) {
  const [note, setNote] = useState(had?.note ?? '')
  const [cls, setCls] = useState((had?.classes ?? []).join(', '))
  const trademark = c.about.includes('Клас') || /знак/i.test(c.title)
  return (
    <div className="flex flex-col gap-2 border-t border-border pt-3">
      <p className="font-bold">
        {c.title}
        {had?.result && <span className="font-normal"> — {results[had.result]}</span>}
      </p>
      <Quiet>{c.about}</Quiet>
      {c.links.length > 0 && (
        <p className="flex flex-wrap gap-4">
          {c.links.map(([t, url]: [string, string]) => (
            <a key={url} href={url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
              {t}
            </a>
          ))}
        </p>
      )}
      {trademark && <Input aria-label="Класи, у яких шукали" placeholder={`Класи: ${classes.join(', ')}`} value={cls} onChange={(e) => setCls(e.target.value)} />}
      <Input aria-label="Що знайшли" placeholder="Що знайшли" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap gap-3">
        {Object.entries(results).map(([k, t]) => (
          <Button key={k} size="sm" variant="outline" aria-pressed={had?.result === k} onClick={() => onSave({ result: k, note, classes: cls })}>
            {t}
          </Button>
        ))}
      </div>
    </div>
  )
}

function Scores({ x, criteria, onSave }: { x: Loose; criteria: string[]; onSave: (p: Record<string, number>) => void }) {
  const [points, setPoints] = useState<Record<string, number>>(x.my_scores)
  return (
    <More fold title="Оцінити наодинці">
      <Quiet>Кожен оцінює сам. Чужі оцінки не показуємо, доки ти не поставиш свої.</Quiet>
      {criteria.map((c) => (
        <Pick
          key={c}
          label={c}
          value={String(points[c] ?? '')}
          options={[['', 'не оцінено'], ['1', '1 — ні'], ['2', '2'], ['3', '3'], ['4', '4'], ['5', '5 — так']]}
          onChange={(v) => setPoints({ ...points, [c]: Number(v) })}
        />
      ))}
      <Button variant="outline" size="sm" className="w-fit" disabled={criteria.some((c) => !points[c])} onClick={() => onSave(points)}>
        Записати оцінки «{x.name}»
      </Button>
    </More>
  )
}

/** Сумніви людей і чи є на них відповідь у картці товару. */
export function Doubts() {
  const { api, q, take } = useBlock('/book/doubts')
  const { run, busy, Err } = useDo(q.reload)
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-6">
          {!d.doubts.length && <Soon of="doubts">Сумніви людей з’являться разом із портретами на кроці 2.</Soon>}
          {d.left > 0 && (
            <p className="text-lg">
              Без відповіді лишилося: {d.left}. Найчастіше бояться одного: «{d.top}».
            </p>
          )}
          {d.doubts.map((x: Loose) => (
            <article key={x.text} className="flex flex-col gap-2 border-t border-border pt-4">
              <p className="text-lg font-bold">«{x.text}»</p>
              {take ? <Reply key={x.answer} x={x} busy={busy} onSave={(answer) => run(() => reply(api, x.text, answer))} /> : <p>{x.answer || 'Відповіді ще немає.'}</p>}
              <Quiet>{people(x.people)}</Quiet>
              <More title="Що сказали">
                {x.quotes.slice(0, 4).map((y: Loose, i: number) => (
                  <Said key={i} quote={y.quote} who={y.who} />
                ))}
              </More>
            </article>
          ))}
          <Err />
        </div>
      )}
    </Loaded>
  )
}

/** Відповідь лягає в таблицю «Відповіді на сумніви». Решту рядків беремо свіжими, щоб не стерти чужі. */
const reply = async (api: PathApi, doubt: string, answer: string) => {
  const rows = (await api.sheet('answers')).data as SheetRow[]
  await api.saveSheet('answers', [...rows.filter((r) => r.doubt !== doubt), ...(answer.trim() ? [{ doubt, answer: answer.trim() }] : [])])
}

function Reply({ x, busy, onSave }: { x: Loose; busy: boolean; onSave: (v: string) => void }) {
  const [v, setV] = useState<string>(x.answer)
  return (
    <form
      className="flex max-w-xl flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        onSave(v)
      }}
    >
      <Grow rows={2} className="min-h-20 text-base" aria-label={`Що про це написано в картці товару: ${x.text}`} placeholder="Що про це написано в картці товару" value={v} onChange={(e) => setV(e.target.value)} />
      <Button type="submit" size="sm" variant="outline" className="w-fit" disabled={busy || v.trim() === x.answer}>
        Записати відповідь
      </Button>
    </form>
  )
}
