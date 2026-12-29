import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { pathApi } from '../api'
import { toNumber } from '../AnswerField'
import { MainButton, ModelButton, More, Said, share } from '../bits'
import { TRUST } from '../links'
import type { BlockProps } from './kit'
import { H, Loaded, Pick, Quiet, useBlock, useDo } from './kit'

const people = (n: number) => `${n} ${plural(n, 'людина', 'людини', 'людей')}`

/** Анкета: чи питає вона про минуле, і чого ще бракує. Повний редактор лишається ведучому. */
export function Survey() {
  const { api, q, take, id } = useBlock('/plan/checks')
  const plan = useApi(() => api.get('/plan'), [id])
  const { run, busy, Err } = useDo(async () => {
    await q.reload()
    await plan.reload()
  })
  return (
    <Loaded q={q}>
      {(d) =>
        !d.has_plan ? (
          <div className="flex flex-col items-start gap-4">
            <H>Анкети ще немає</H>
            <p>Сонар складе чернетку з ваших припущень: спершу про останню покупку, потім про незручності, тоді вибір, і лише наприкінці про вашу ідею.</p>
            {take && (
              <MainButton disabled={busy} onClick={() => run(() => api.post('/plan/draft'))}>
                Скласти чернетку
              </MainButton>
            )}
            <Err />
          </div>
        ) : (
          <div className="flex flex-col gap-8">
            <p className="text-lg">
              Запитань: {d.balance.plan_questions}. Про те, що вже було: {d.balance.past_questions}. Минуле люди знають краще, ніж майбутнє.
            </p>
            {d.add.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Варто додати</H>
                <ul className="flex flex-col gap-4">
                  {d.add.map((a: Loose) => (
                    <li key={a.kind} className="flex flex-col items-start gap-2">
                      <p className="font-bold">{a.title ?? a.text}</p>
                      {a.why && <Quiet>{a.why}</Quiet>}
                      {take && (
                        <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => api.post(`/plan/checks/${a.kind}`))}>
                          Додати до анкети
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
                <Err />
              </section>
            )}
            <section className="flex flex-col gap-3">
              <H>Що питаємо</H>
              <ol className="flex list-decimal flex-col gap-3 pl-6">
                {(plan.data?.questions ?? []).map((x: Loose) => (
                  <li key={x.id}>
                    {x.text}
                    {x.options?.length > 0 && <span className="text-muted-foreground"> — {x.options.map((o: string | Loose) => (typeof o === 'string' ? o : o.text)).join(', ')}</span>}
                  </li>
                ))}
              </ol>
            </section>
            {plan.data?.interview_guide?.length > 0 && (
              <More title="Про що розпитати в розмові">
                <ul className="list-disc pl-6">
                  {plan.data!.interview_guide.map((x: string | Loose, i: number) => (
                    <li key={i}>{typeof x === 'string' ? x : x.text}</li>
                  ))}
                </ul>
              </More>
            )}
            <CopyPlan questions={plan.data?.questions ?? []} />
            <EditorLink to="plan">Змінити запитання</EditorLink>
          </div>
        )
      }
    </Loaded>
  )
}

function CopyPlan({ questions }: { questions: Loose[] }) {
  const [done, setDone] = useState('')
  const text = questions.map((q, i) => [`${i + 1}. ${q.text}`, ...(q.options ?? []).map((o: string | Loose) => `   – ${typeof o === 'string' ? o : o.text}`)].join('\n')).join('\n\n')
  if (!questions.length) return null
  return (
    <div className="flex items-center gap-4">
      <Button variant="outline" onClick={() => navigator.clipboard.writeText(text).then(() => setDone('Скопійовано. Вставте у форму.'), () => setDone('Браузер не дав скопіювати.'))}>
        Скопіювати анкету
      </Button>
      <p role="status">{done}</p>
    </div>
  )
}

function EditorLink({ to, children }: { to: string; children: string }) {
  const { id, canEdit } = useProject()
  return canEdit ? (
    <Link to={`/projects/${id}/${to}`} className="w-fit underline underline-offset-4">
      {children}
    </Link>
  ) : null
}

const WHO: Record<string, string> = { own: 'знали нас', strangers: 'не знали нас', unknown: 'не знаємо' }

/** Хто відповів: свої й незнайомі. Без цього не зрозуміло, кого ми чуємо. */
export function People() {
  const { api, q, take } = useBlock('/people')
  const { canEdit } = useProject()
  const { run, busy, Err } = useDo(q.reload)
  const [file, setFile] = useState<File | null>(null)
  const [aud, setAud] = useState('strangers')
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {d.people === 0 ? (
            <p className="text-lg">Відповідей ще немає.</p>
          ) : (
            <p className="text-lg">
              Відповіли {people(d.people)}: {d.own} вас знали, {d.strangers} не знали{d.unknown ? `, про ${d.unknown} невідомо` : ''}. Розмов: {d.talks}.
            </p>
          )}
          {d.minors > 0 && <p>Молодших за 18: {d.minors}. Їхні відповіді не беремо до уваги без згоди батьків.</p>}
          {canEdit && (
            <form
              className="flex max-w-xl flex-col gap-4"
              onSubmit={(e) => {
                e.preventDefault()
                if (file) void run(() => api.file(`/files?audience=${aud}`, file)).then(() => setFile(null))
              }}
            >
              <H>Додати, що дізналися</H>
              <Quiet>Таблиця з відповідями або запис розмови текстом. Імена й телефони Сонар прибирає сам.</Quiet>
              <input type="file" accept=".csv,.xlsx,.txt,.docx,.md,.json,.srt,.vtt" aria-label="Файл із відповідями" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <Pick label="Ці люди вас знали?" value={aud} onChange={setAud} options={[['strangers', 'ні, незнайомі'], ['own', 'так, наша аудиторія'], ['', 'написано в самій таблиці']]} />
              <Button type="submit" className="w-fit" variant="outline" disabled={!file || busy}>
                Додати
              </Button>
              <Err />
            </form>
          )}
          {d.list.length > 0 && (
            <More title="Позначити, хто з них вас знав">
              <ul className="flex flex-col gap-2">
                {d.list.map((r: Loose) => (
                  <li key={r.id} className="grid grid-cols-[5rem_1fr] items-center gap-4">
                    <span>{r.code}</span>
                    <Pick
                      hideLabel
                      disabled={!take}
                      label={`${r.code}: чи знала вас ця людина`}
                      value={r.audience ?? 'unknown'}
                      options={Object.entries(WHO)}
                      onChange={(v) => run(() => api.put('/people/audience', { codes: [r.code], audience: v }))}
                    />
                  </li>
                ))}
              </ul>
            </More>
          )}
          <EditorLink to="overview">Розібрати відповіді</EditorLink>
        </div>
      )}
    </Loaded>
  )
}

/** Кого хотіли й хто прийшов. */
export function Groups() {
  const { q, api, id } = useBlock('/people')
  const plan = useApi(() => api.get('/plan'), [id])
  const wanted: string[] = plan.data?.sample_plan?.target_segments ?? []
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="grid gap-8 md:grid-cols-2">
          <div className="flex flex-col gap-3">
            <H>Кого хотіли</H>
            {wanted.length ? (
              <ul className="list-disc pl-6">
                {wanted.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            ) : (
              <Quiet>Не записано.</Quiet>
            )}
          </div>
          <div className="flex flex-col gap-3">
            <H>Хто прийшов</H>
            <p>
              {people(d.people)}: {d.own} вас знали, {d.strangers} не знали.
            </p>
            {d.strangers < d.own && <p>Незнайомих менше, ніж своїх. Висновки більше говорять про ваше коло, ніж про ринок.</p>}
          </div>
        </div>
      )}
    </Loaded>
  )
}

/** Чи можна вірити словам: намір, запас міцності, дві версії запитання, сумнівні анкети. */
export function Words() {
  const [need, setNeed] = useState('')
  const part = toNumber(need) / 100
  const path = part > 0 && part <= 1 ? `/words?needed=${part}` : '/words'
  const { q } = useBlock(path)
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.forms && <p className="text-lg">Анкет ще немає, тож перевіряти нічого.</p>}
          {d.intent && (
            <section className="flex flex-col gap-3">
              <H>Скільки «куплю» справжні</H>
              <p className="text-lg">
                «Куплю» сказали {d.intent.all.k} з {d.intent.all.n}. Упевнено — {d.intent.sure.k}.
                {d.intent.fans_not_buyers > 0 && ` ${d.intent.fans_not_buyers} із них нічого схожого давно не купували.`}
              </p>
              {d.intent.margin?.holds ? (
                <p>Рішення встоїть, навіть якщо слова дотримає лише кожен {d.intent.margin.one_in}-й.</p>
              ) : (
                <p>Навіть якщо всі дотримають слова, цього не досить.</p>
              )}
              <label className="flex flex-wrap items-center gap-3">
                Вам досить, щоб купили
                <Input className="w-24" inputMode="decimal" value={need} placeholder={String(Math.round((d.intent.needed ?? 0.05) * 100))} onChange={(e) => setNeed(e.target.value)} />
                відсотків людей
              </label>
            </section>
          )}
          {d.price && (
            <section className="flex flex-col gap-3">
              <H>Ціна, яку назвали</H>
              <p className="text-lg">
                Посередині {Math.round(d.price.named)} грн. З поправкою на те, що в анкетах завищують, — близько {Math.round(d.price.corrected)} грн.
              </p>
              <Quiet>
                Відповіли {people(d.price.n)}, більшість між {Math.round(d.price.low)} і {Math.round(d.price.high)} грн.
              </Quiet>
            </section>
          )}
          {d.versions?.map((v: Loose) => (
            <section key={v.id} className="flex flex-col gap-3">
              <H>{v.differs ? 'Відповідь залежить від формулювання' : 'Формулювання не вплинуло'}</H>
              <p>
                «{v.text_a}» — «так» каже {share(v.share_a)}.
              </p>
              <p>
                «{v.text_b}» — «так» каже {share(v.share_b)}.
              </p>
              {v.differs && <p>Цьому числу не можна вірити, доки не домовитеся, як питати.</p>}
            </section>
          ))}
          {d.repeat && (
            <More title="Чи відповідають люди однаково, коли питаєш удруге">
              <p>
                Те саме запитання іншими словами отримало ту саму відповідь у {share(d.repeat.observed)} випадків. Випадково було б {share(d.repeat.chance)}.
              </p>
            </More>
          )}
          {d.doubtful?.length > 0 && (
            <section className="flex flex-col gap-3">
              <H>Анкети, яким не дуже віриться: {d.doubtful.length}</H>
              <Quiet>Ми їх не видаляємо. Кожен висновок пораховано і з ними, і без них.</Quiet>
              {d.doubtful.map((x: Loose) => (
                <More key={x.code} title={x.code}>
                  <ul className="list-disc pl-6">
                    {x.notes.map((n: string) => (
                      <li key={n}>{n}</li>
                    ))}
                  </ul>
                </More>
              ))}
            </section>
          )}
          <SayAndDo />
        </div>
      )}
    </Loaded>
  )
}

/** Кажуть одне, купують інше: дві цитати однієї людини поруч. */
function SayAndDo() {
  const { q } = useBlock('/insights')
  const gaps: Loose[] = q.data?.say_do_gaps ?? []
  if (!gaps.length) return null
  return (
    <section className="flex flex-col gap-4">
      <H>Кажуть одне, купують інше</H>
      {gaps.map((g, i) => (
        <div key={i} className="grid gap-4 md:grid-cols-2">
          <Said quote={g.says} who={`${g.respondent} каже`} />
          <Said quote={g.does} who="а зробила ця людина ось що" />
        </div>
      ))}
      <Quiet>Вірте покупкам. Слова показують, якою людина хоче бути.</Quiet>
    </section>
  )
}

/** Зв'язки між відповідями, і зі стилем одягу теж. Це привід придивитися, а не факт. */
export function Links() {
  const { q } = useBlock('/links')
  return (
    <Loaded q={q}>
      {(d) => {
        const rows: Loose[] = [...d.links].sort((a, b) => Number(b.style) - Number(a.style))
        const side = (x: Loose) => (
          <>
            «{x.option}»{!x.said && <span className="text-muted-foreground"> ({x.text})</span>}
          </>
        )
        const row = (l: Loose, i: number) => (
          <li key={i} className="flex flex-col gap-2 border-t border-border pt-4">
            <p className="text-lg">
              Хто {l.a.said ? 'говорив на тему' : 'відповів'} {side(l.a)}, той {l.direction} {l.b.said ? 'говорить на тему' : 'відповідає'} {side(l.b)}.
            </p>
            <p>
              {l.k} з {l.n}, а серед решти {l.rest_k} з {l.rest_n}.
            </p>
            <More title="Чому це може бути не так">
              <ul className="list-disc pl-6">
                {l.maybe.map((m: string) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            </More>
          </li>
        )
        const style = rows.filter((l) => l.style)
        const rest = rows.filter((l) => !l.style)
        return (
          <div className="flex flex-col gap-8">
            <p className="text-lg">
              Тут те, що в цих людей ходить парами. {d.tested > 0 && `Це може бути й збігом: серед ${d.tested} перевірених пар кілька завжди збігаються випадково.`} Причину видно лише в розмові.
            </p>
            {!rows.length && <p>{d.tested ? `Певних зв’язків немає${d.has_style ? `, зі стилем одягу теж (перевірено ${d.style_tested} пар)` : ''}. Не варто ділити людей на групи силоміць.` : 'Поки замало людей, щоб шукати зв’язки.'}</p>}
            {style.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Стиль одягу і відповіді</H>
                <ul className="flex flex-col gap-4">{style.map(row)}</ul>
              </section>
            )}
            {d.has_style && !style.length && rows.length > 0 && <Quiet>Певних зв’язків зі стилем одягу немає: перевірено {d.style_tested} пар.</Quiet>}
            {!d.has_style && <Quiet>В анкеті немає запитання про стиль одягу. Додайте його, і Сонар подивиться, чи пов’язаний він із рештою відповідей.</Quiet>}
            {rest.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Інші зв’язки</H>
                <ul className="flex flex-col gap-4">{rest.map(row)}</ul>
              </section>
            )}
            {d.weak?.length > 0 && (
              <section className="flex flex-col gap-4">
                <H>Схоже на зв’язок, але це може бути збіг</H>
                <Quiet>Людей замало, щоб відрізнити одне від одного. Рішень на цьому не будуйте. Спитайте про це в наступних розмовах.</Quiet>
                <ul className="flex flex-col gap-4">{d.weak.map(row)}</ul>
              </section>
            )}
            {d.styles?.length > 0 && (
              <More title="Як одягаються ці люди">
                <ul>
                  {d.styles.map((s: Loose) => (
                    <li key={s.option}>
                      {s.option}: {s.k} з {s.n}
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

/** Портрети з відповідей. Риса без цитати позначена як здогад. */
export function Portraits() {
  const { api, q, take } = useBlock('/book/people')
  const { run, Err } = useDo(q.reload)
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.portraits.length && <p className="text-lg">{d.ready ? 'Портрети складаються з відповідей людей, а не з уяви.' : 'Портретів ще немає: спершу треба розібрати відповіді.'}</p>}
          {d.portraits.map((p: Loose) => (
            <article key={p.id} className="flex flex-col gap-4 border-t-2 border-foreground pt-4">
              <H>{p.name}</H>
              <p className="text-lg">{p.situation}</p>
              <dl className="flex flex-col gap-3">
                {p.traits.map((t: Loose, i: number) => (
                  <div key={i}>
                    <dt className="text-muted-foreground">{t.kind}</dt>
                    <dd className="flex flex-col gap-2">
                      <span>
                        {t.text}
                        {t.guess ? <b> · здогад</b> : t.people ? <span className="text-muted-foreground"> · {people(t.people)}</span> : null}
                      </span>
                      {t.quotes?.length > 0 && (
                        <More title="Що сказали">
                          {t.quotes.map((x: Loose, k: number) => (
                            <Said key={k} quote={x.quote} who={x.who} />
                          ))}
                        </More>
                      )}
                      {take && !t.guess && (
                        <button type="button" className="w-fit cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => run(() => api.patch(`/book/people/${p.id}`, { drop: i }))}>
                          Це не про них
                        </button>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
              <Quiet>На цьому портреті — слова {people(p.people)}.</Quiet>
            </article>
          ))}
          <Err />
          {take && d.ready && (
            <ModelButton price={d.price} doing="Перечитує всі відповіді, шукає схожі ситуації і складає з них портрети й шлях клієнта." run={() => api.post('/book/people').then(q.reload)}>
              {d.portraits.length ? 'Скласти наново' : 'Скласти портрети'}
            </ModelButton>
          )}
        </div>
      )}
    </Loaded>
  )
}

/** Шлях клієнта: що робить, що відчуває, де сумнівається. */
export function ClientPath() {
  const { q } = useBlock('/book/people')
  return (
    <Loaded q={q}>
      {(d) =>
        !d.path?.length ? (
          <p>Шлях з’явиться разом із портретами.</p>
        ) : (
          <div className="flex flex-col gap-8">
            <ol className="flex flex-col gap-6">
              {d.path.map((s: Loose) => (
                <li key={s.stage} className="flex flex-col gap-2 border-t border-border pt-4">
                  <h3 className="text-lg font-bold">{s.title}</h3>
                  <p>{s.does}</p>
                  {s.feels && <Quiet>{s.feels}</Quiet>}
                  {s.quotes.length > 0 && (
                    <More title="Що сказали">
                      {s.quotes.map((x: Loose, i: number) => (
                        <Said key={i} quote={x.quote} who={x.who} />
                      ))}
                    </More>
                  )}
                </li>
              ))}
            </ol>
            {d.doubts.length > 0 && (
              <section className="flex flex-col gap-2">
                <H>Де вони сумніваються</H>
                <ul className="flex flex-col gap-1">
                  {d.doubts.map((x: Loose) => (
                    <li key={x.text}>
                      «{x.text}» — {people(x.people)}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
        )
      }
    </Loaded>
  )
}

/** Конкуренти: що видно в них самих. Оцінку моделі відділено від спостережень. */
export function Competitors() {
  const { api, q, take, id } = useBlock<Loose[]>('/competitors')
  const { run, busy, Err } = useDo(q.reload)
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [notes, setNotes] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const { canEdit } = useProject()
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.length && <p className="text-lg">Додайте три-п’ять брендів, схожих на вас, і три, які точно не ви.</p>}
          {d.map((c) => (
            <article key={c.id} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
              <H>{c.name}</H>
              {c.notes && <p>{c.notes}</p>}
              {c.facts?.prices?.length > 0 && <p>{c.facts.prices.map((p: Loose) => `${p.category}: ${Math.round(p.price)} грн`).join('; ')}</p>}
              {c.facts?.sold_out?.length > 0 && <p>Бачили «розпродано»: {c.facts.sold_out.map((x: Loose | string) => (typeof x === 'string' ? x : [x.item, x.date ?? x.at].filter(Boolean).join(', '))).join('; ')}</p>}
              {c.facts?.reviews?.length > 0 && (
                <More title="Відгуки, які ви виписали">
                  {c.facts.reviews.map((r: string, i: number) => (
                    <Said key={i} quote={r} />
                  ))}
                </More>
              )}
              {c.profile?.positioning && (
                <More title="Як це бачить модель">
                  <p>{c.profile.positioning}</p>
                  {c.profile.overlap && <p>{c.profile.overlap}</p>}
                  <Quiet>Це оцінка за вашими нотатками, а не факт.</Quiet>
                </More>
              )}
            </article>
          ))}
          {take && (
            <div className="grid gap-8 md:grid-cols-2">
              <form
                className="flex flex-col gap-3"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() => api.post('/competitors', { name, url, notes })).then(() => {
                    setName('')
                    setUrl('')
                    setNotes('')
                  })
                }}
              >
                <h3 className="font-bold">Додати бренд</h3>
                <Input required aria-label="Назва бренду" placeholder="Назва" value={name} onChange={(e) => setName(e.target.value)} />
                <Input aria-label="Посилання" placeholder="Посилання" value={url} onChange={(e) => setUrl(e.target.value)} />
                <Input aria-label="Що в ньому помітили" placeholder="Що помітили" value={notes} onChange={(e) => setNotes(e.target.value)} />
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !name.trim()}>
                  Додати
                </Button>
              </form>
              <form
                className="flex flex-col gap-3"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (file) void run(() => api.file('/competitors/import', file))
                }}
              >
                <h3 className="font-bold">Або таблицею</h3>
                <Quiet>Стовпчики: бренд, річ, ціна, розпродано, дата, відгук.</Quiet>
                <input type="file" accept=".csv" aria-label="Таблиця конкурентів" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !file}>
                  Завантажити
                </Button>
              </form>
            </div>
          )}
          <Err />
          {canEdit && (
            <Link to={`/projects/${id}/competitors`} className="w-fit underline underline-offset-4">
              Мапа й докладні профілі
            </Link>
          )}
        </div>
      )}
    </Loaded>
  )
}

/** Ціни в тій самій категорії поруч із тим, що назвали люди. */
export function Prices() {
  const { api, q, id } = useBlock<Loose[]>('/competitors/prices')
  const words = useApi(() => api.get('/words'), [id])
  const p = words.data?.price
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-6">
          {!d.length && <p>Цін конкурентів ще немає. Випишіть їх у таблицю конкурентів.</p>}
          {d.map((c) => (
            <p key={c.category} className="text-lg">
              {c.category[0].toUpperCase() + c.category.slice(1)}: від {Math.round(c.min)} до {Math.round(c.max)} грн, посередині {Math.round(c.median)}. Найдешевше {c.cheapest}, найдорожче {c.dearest}.
            </p>
          ))}
          {p && (
            <p className="text-lg">
              Люди називають нормальною ціну близько {Math.round(p.named)} грн. Відповіли {people(p.n)}.
            </p>
          )}
          <Quiet>Ціна конкурента показує, що продають. Чи за нею купують, видно лише там, де річ закінчується.</Quiet>
        </div>
      )}
    </Loaded>
  )
}

const FOUND: Record<string, string> = { supports: 'за', contradicts: 'проти', mixed: 'і так, і ні' }

/** Що кажуть дослідження про найхиткіші припущення. Вони не піднімають довіру до ваших висновків. */
export function Literature() {
  const { api, q, take } = useBlock('/research/literature')
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          <Quiet>{d.note}</Quiet>
          {!d.ready && <p>Пошук відкриється, коли відповіді людей розібрано й висновки збережено: інакше чужі слова вплинули б на них.</p>}
          {d.checked.map((c: Loose, i: number) => (
            <article key={i} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
              <h2 className="text-lg font-bold">{c.target}</h2>
              <p>
                {c.status === 'found' ? `Знайшлося: за — ${c.supports}, проти — ${c.contradicts}.` : c.status_label}
              </p>
              {c.reasons?.length > 0 && <Quiet>Чому обережно: {c.reasons.join('; ')}.</Quiet>}
              {c.sources.length > 0 && (
                <More title="Джерела">
                  {c.sources.map((s: Loose) => (
                    <div key={s.doi || s.url} className="flex flex-col gap-1">
                      <p>
                        <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
                          {s.title}
                        </a>
                        , {s.venue} {s.year}
                      </p>
                      <p>
                        {FOUND[s.stance] ? `${FOUND[s.stance][0].toUpperCase()}${FOUND[s.stance].slice(1)}: ` : ''}
                        {s.finding}
                      </p>
                      <Quiet>
                        {s.measured === 'deeds' ? 'Міряли вчинки.' : 'Міряли слова.'} {s.why_similar}
                      </Quiet>
                    </div>
                  ))}
                </More>
              )}
              {c.cheapest && <p>Як перевірити у своїх: {c.cheapest}</p>}
            </article>
          ))}
          {d.ready && d.targets.length > 0 && !d.checked.length && (
            <section className="flex flex-col gap-2">
              <H>Що перевіримо</H>
              <ul className="list-disc pl-6">
                {d.targets.map((t: Loose) => (
                  <li key={t.text}>{t.text}</li>
                ))}
              </ul>
            </section>
          )}
          {take && d.ready && d.targets.length > 0 && (
            <ModelButton price={d.price} doing="Шукає для кожного припущення роботи за і проти, звіряє їх із науковим каталогом і відкидає ті, яких там немає." run={() => api.post('/research/literature').then(q.reload)}>
              {d.checked.length ? 'Пошукати ще раз' : 'Пошукати дослідження'}
            </ModelButton>
          )}
        </div>
      )}
    </Loaded>
  )
}

/** Припущення: спершу найважливіші з найслабшою опорою. */
export function Assumptions() {
  const { api, q, take } = useBlock<Loose[]>('/assumptions')
  const { run, Err } = useDo(q.reload)
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-6">
          {!d.length && <p>Припущень ще немає.</p>}
          {d.map((h) => (
            <article key={h.id} className="flex flex-col gap-3 border-t border-border pt-4">
              <p className="text-lg">{h.text}</p>
              <Quiet>{h.heard.length ? TRUST[h.level] : 'люди про це ще нічого не сказали'}</Quiet>
              {h.heard.map((x: Loose) => (
                <More key={x.key} title={`Що сказали: ${people(x.people)}`}>
                  {x.for.map((y: Loose, i: number) => (
                    <Said key={i} {...(y as { quote: string; who: string })} />
                  ))}
                  {x.against.length > 0 && <p className="font-bold">І протилежне</p>}
                  {x.against.map((y: Loose, i: number) => (
                    <Said key={i} {...(y as { quote: string; who: string })} />
                  ))}
                </More>
              ))}
              {take && (
                <div className="max-w-sm text-base">
                  <Pick
                    label="Якщо це неправда, то"
                    value={String(h.importance)}
                    options={[['1', 'мало що зміниться'], ['2', 'доведеться щось переробити'], ['3', 'усе розсиплеться']]}
                    onChange={(v) => run(() => api.put(`/assumptions/${h.id}`, { importance: Number(v) }))}
                  />
                </div>
              )}
            </article>
          ))}
          <Err />
        </div>
      )}
    </Loaded>
  )
}

/** Три найближчі архетипи і вибори, які до них привели. */
export function Archetypes({ topic }: BlockProps) {
  const rows = topic?.archetypes ?? []
  if (!rows.length) return null
  return (
    <section className="flex flex-col gap-4">
      <H>На кого він схожий</H>
      {rows.map((a) => (
        <div key={a.name} className="flex flex-col gap-1">
          <p>
            <b>{a.name}</b> {a.about}
          </p>
          <Quiet>Бо ви обрали: {a.because.map((b) => b.text).join(', ')}</Quiet>
        </div>
      ))}
      <Quiet>Це зручна мова, а не наука. Оберіть один головний і один-два додаткові.</Quiet>
    </section>
  )
}

/** Перевірка вчинком: поріг пишуть до того, як побачили людей. */
export function Deeds() {
  const { api, q, take, id } = useBlock<Loose[]>('/behavior-tests')
  const sig = useApi(() => pathApi(id).get('/signals'), [id])
  const { run, busy, Err } = useDo(q.reload)
  const [f, setF] = useState({ claim: '', rung: '4', what: '', p0: '' })
  const claims: Loose[] = sig.data?.signals ?? []
  if (!claims.length && !q.data?.length) return null
  return (
    <Loaded q={q}>
      {(d) => (
        <section className="flex flex-col gap-4">
          <H>Перевірити вчинком</H>
          {d.map((t) => (
            <Deed key={t.id} t={t} take={take} onSave={(seen, did) => run(() => api.put(`/behavior-tests/${t.id}/result`, { seen, did }))} />
          ))}
          {take && (
            <More title="Додати перевірку">
              <form
                className="flex max-w-xl flex-col gap-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() => api.post('/behavior-tests', { claim: f.claim || claims[0]?.claim, rung: Number(f.rung), what: f.what, p0: toNumber(f.p0) / 100 }))
                }}
              >
                <Pick label="Що перевіряємо" value={f.claim} onChange={(claim) => setF({ ...f, claim })} options={claims.map((c) => [c.claim, c.title])} />
                <Pick label="Що людина має зробити" value={f.rung} onChange={(rung) => setF({ ...f, rung })} options={Object.entries((sig.data?.rungs ?? {}) as Record<string, string>).filter(([k]) => Number(k) >= 3)} />
                <label className="flex flex-col gap-2">
                  <span className="font-bold">Що саме покажете і де</span>
                  <Input value={f.what} onChange={(e) => setF({ ...f, what: e.target.value })} />
                </label>
                <label className="flex flex-col gap-2">
                  <span className="font-bold">Нижче якого відсотка це провал</span>
                  <Input className="w-32" inputMode="decimal" value={f.p0} onChange={(e) => setF({ ...f, p0: e.target.value })} />
                  <Quiet>Запишіть до початку. Поріг, вигаданий після результату, нічого не доводить.</Quiet>
                </label>
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !f.what.trim() || !(toNumber(f.p0) > 0)}>
                  Записати
                </Button>
              </form>
            </More>
          )}
          <Err />
        </section>
      )}
    </Loaded>
  )
}

function Deed({ t, take, onSave }: { t: Loose; take: boolean; onSave: (seen: number, did: number) => void }) {
  const [seen, setSeen] = useState(String(t.seen ?? ''))
  const [did, setDid] = useState(String(t.did ?? ''))
  return (
    <div className="flex flex-col gap-2 border-t border-border pt-4">
      <p>{t.what}</p>
      <Quiet>
        Провал, якщо менше за {share(t.p0)}. {t.outcome_label}.
      </Quiet>
      {take && (
        <form
          className="flex flex-wrap items-end gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            onSave(Number(seen), Number(did))
          }}
        >
          <label className="flex flex-col gap-1">
            Побачили
            <Input className="w-28" inputMode="numeric" value={seen} onChange={(e) => setSeen(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1">
            Зробили
            <Input className="w-28" inputMode="numeric" value={did} onChange={(e) => setDid(e.target.value)} />
          </label>
          <Button type="submit" variant="outline" disabled={!seen || !did}>
            Записати
          </Button>
        </form>
      )}
    </div>
  )
}

/** «Що сказали люди»: висновки звичайною мовою, спершу ті, на які можна спиратися. */
export function Heard() {
  const { q } = useBlock('/signals')
  return (
    <Loaded q={q}>
      {(d) =>
        !d.signals.length ? (
          <p className="text-lg">Висновки з’являться, коли відповіді людей розберуть.</p>
        ) : (
          <div className="flex flex-col gap-6">
            {[...d.signals]
              .sort((a: Loose, b: Loose) => b.level - a.level || b.n_respondents - a.n_respondents)
              .map((x: Loose) => (
                <article key={x.key} className="flex flex-col gap-2 border-t border-border pt-4">
                  <h3 className="text-lg font-bold">{x.title}</h3>
                  <p>{x.claim}</p>
                  <Quiet>
                    {TRUST[x.level]} · {people(x.n_respondents)}
                    {x.own_only ? ' · лише ті, хто вас знає' : ''}
                  </Quiet>
                  <More title="Що саме сказали">
                    {x.evidence.slice(0, 4).map((e: Loose, i: number) => (
                      <Said key={i} quote={e.quote} who={e.respondent} />
                    ))}
                    {x.counter_evidence.length > 0 && <p className="font-bold">І протилежне</p>}
                    {x.counter_evidence.slice(0, 3).map((e: Loose, i: number) => (
                      <Said key={i} quote={e.quote} who={e.respondent} />
                    ))}
                  </More>
                </article>
              ))}
            <Deeds />
          </div>
        )
      }
    </Loaded>
  )
}

