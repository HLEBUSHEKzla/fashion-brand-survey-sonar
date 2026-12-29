import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { useProject } from '@/lib/project'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { toNumber } from '../AnswerField'
import { MainButton, ModelButton, More, Said, share } from '../bits'
import type { BlockProps } from './kit'
import { day, H, Loaded, Pick, Quiet, useBlock, useDo } from './kit'
import { Gaps } from './ours'
import { Soon } from './soon'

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
                    {x.text_b && <span className="block">або: {x.text_b}</span>}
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
            <Versions questions={plan.data?.questions ?? []} take={take} busy={busy} save={(q, text_b) => run(() => api.put(`/plan/questions/${q}/version`, { text_b }))} />
            <CopyPlan questions={plan.data?.questions ?? []} />
            <EditorLink to="plan">Змінити запитання</EditorLink>
          </div>
        )
      }
    </Loaded>
  )
}

/** Те саме запитання двома способами: видно, чи не формулювання дало таку відповідь. */
function Versions({ questions, take, busy, save }: { questions: Loose[]; take: boolean; busy: boolean; save: (q: string, text: string) => Promise<unknown> }) {
  const fits = questions.filter((q) => ['single', 'multi'].includes(q.type) && q.method !== 'attention_check')
  const [id, setId] = useState('')
  const [text, setText] = useState('')
  const q = fits.find((x) => x.id === id) ?? fits[0]
  if (!q || !take) return null
  return (
    <More fold title="Поставити запитання двома способами">
      <p>Половина людей побачить одне формулювання, половина інше. Якщо відповіді різні, винне запитання, а не люди.</p>
      <form
        className="flex max-w-xl flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault()
          void save(q.id, text).then(() => setText(''))
        }}
      >
        <Pick label="Яке запитання" value={q.id} options={fits.map((x) => [x.id, x.text])} onChange={setId} />
        <label className="flex flex-col gap-2">
          <span className="font-bold">Те саме іншими словами</span>
          <Input value={text} placeholder={q.text_b ?? ''} onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="flex flex-wrap gap-4">
          <Button type="submit" variant="outline" disabled={busy || !text.trim()}>
            Записати
          </Button>
          {q.text_b && (
            <Button variant="ghost" disabled={busy} onClick={() => save(q.id, '')}>
              Лишити одне формулювання
            </Button>
          )}
        </div>
      </form>
    </More>
  )
}

function CopyPlan({ questions }: { questions: Loose[] }) {
  const [done, setDone] = useState('')
  const twice = questions.filter((q) => q.text_b)
  const text = (b: boolean) =>
    questions.map((q, i) => [`${i + 1}. ${b && q.text_b ? q.text_b : q.text}`, ...(q.options ?? []).map((o: string | Loose) => `   – ${typeof o === 'string' ? o : o.text}`)].join('\n')).join('\n\n')
  const copy = (b: boolean) => navigator.clipboard.writeText(text(b)).then(() => setDone('Скопійовано. Вставте у форму.'), () => setDone('Браузер не дав скопіювати.'))
  if (!questions.length) return null
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-4">
        <Button variant="outline" onClick={() => copy(false)}>
          {twice.length ? 'Скопіювати версію А' : 'Скопіювати анкету'}
        </Button>
        {twice.length > 0 && (
          <Button variant="outline" onClick={() => copy(true)}>
            Скопіювати версію Б
          </Button>
        )}
        <p role="status">{done}</p>
      </div>
      {twice.length > 0 && (
        <Quiet>
          Зробіть дві форми й роздавайте їх навмання. У таблиці відповідей додайте стовпчик {twice.map((q) => `«${q.id}_version»`).join(', ')} і впишіть A або B.
        </Quiet>
      )}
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

const WHO: Record<string, string> = { own: 'знали нас', strangers: 'не знали нас', unknown: 'невідомо' }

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
          {d.unknown > 0 && <p>Поки людину не позначено, Сонар не вважає її незнайомою.</p>}
          {d.people > 0 && <OwnAndStrangers />}
          <EnoughTalks talks={d.talks} />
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
            <More fold title="Позначити, хто з них вас знав">
              <ul className="flex flex-col gap-2">
                {d.list.map((r: Loose) => (
                  <li key={r.id} className="grid grid-cols-[5rem_1fr] items-center gap-4">
                    <span>{r.code}</span>
                    <Pick
                      hideLabel
                      disabled={!take}
                      label={`${r.code}: чи знала вас ця людина`}
                      value={r.audience || 'unknown'}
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

/** Свої прихильніші за ринок. Де вони відповідають інакше, видно лише поруч із незнайомими. */
function OwnAndStrangers() {
  const { q } = useBlock('/people/compare')
  const d = q.data
  if (!d) return null
  const enough = Math.min(d.own, d.strangers) >= d.min_group
  return (
    <section className="flex flex-col gap-3">
      <H>Чи однаково відповідають свої й незнайомі</H>
      {!enough ? (
        <p>Зарано порівнювати: у кожній групі треба хоча б {people(d.min_group)}.</p>
      ) : d.found.length ? (
        <>
          <p>Тут вони розходяться. Про ринок більше кажуть незнайомі.</p>
          <Gaps rows={d.found} left="свої" right="незнайомі" />
        </>
      ) : (
        <p>Помітної різниці немає{d.tested ? `, порівняно відповідей: ${d.tested}` : ''}.</p>
      )}
      <Quiet>
        Велику різницю, як-от 30% проти 65%, видно приблизно від {d.needed.big} {plural(d.needed.big, 'людини', 'людей', 'людей')} у кожній групі, а 30% проти 50% — від {d.needed.small}.
      </Quiet>
    </section>
  )
}

/** Коли досить розмов: останні майже не додають нового. */
function EnoughTalks({ talks }: { talks: number }) {
  const { q } = useBlock('/saturation')
  const tail = q.data?.tail_share
  if (!talks) return null
  if (tail === undefined) return talks < 6 ? <p>Чи досить розмов, стане видно, коли їх буде хоча б шість.</p> : null
  return <p>{tail <= 0.05 ? 'Останні розмови майже не додали нового. Далі корисніше поговорити з кимось зовсім іншим.' : 'Останні розмови ще приносять нове. Поговоріть із кількома людьми ще.'}</p>
}

/** Те саме опитування через кілька місяців. */
export function OverTime() {
  const { q } = useBlock('/people/over-time')
  return (
    <Loaded q={q}>
      {(d) =>
        !d.now ? (
          <Soon of="over_time">
            {d.last ? `Останні відповіді прийшли ${day(d.last)}. ` : 'Відповідей ще немає. '}
            Порівняти буде з чим, коли ви поставите ті самі запитання новим людям щонайменше через {d.min_pause_days} днів.
          </Soon>
        ) : (
          <div className="flex flex-col gap-6">
            <p className="text-lg">
              Тоді, до {day(d.then.until)}, — {people(d.then.people)}. Тепер, від {day(d.now.since)}, — {people(d.now.people)}.
            </p>
            {Math.min(d.then.people, d.now.people) < d.min_group ? (
              <p>Зарано порівнювати: щоразу треба хоча б {people(d.min_group)}.</p>
            ) : d.found.length ? (
              <section className="flex flex-col gap-3">
                <H>Що змінилося</H>
                <Gaps rows={d.found} left="тепер" right="тоді" />
              </section>
            ) : (
              <p>Помітних змін немає{d.tested ? `, порівняно відповідей: ${d.tested}` : ''}.</p>
            )}
            {d.weak.length > 0 && (
              <section className="flex flex-col gap-3">
                <H>Схоже на зміну, але це може бути збіг</H>
                <Gaps rows={d.weak} left="тепер" right="тоді" />
              </section>
            )}
            <Quiet>Удруге відповідали інші люди. Можливо, змінилися не вподобання, а те, хто відповів.</Quiet>
          </div>
        )
      }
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
          {!d.forms && <Soon of="words">Анкет ще немає, тож перевіряти поки нічого.</Soon>}
          {d.intent && (
            <section className="flex flex-col gap-3">
              <H>Скільки «куплю» справжні</H>
              <p className="text-lg">
                «Куплю» сказали {d.intent.all.k} з {d.intent.all.n}.{d.intent.sure ? ` Упевнено — ${d.intent.sure.k}.` : ''}
                {d.intent.fans_not_buyers > 0 && ` ${d.intent.fans_not_buyers} із тих, хто обіцяє, нічого схожого давно не купували.`}
              </p>
              {!d.intent.sure && <Quiet>Наскільки люди впевнені, в анкеті не питали.</Quiet>}
              {d.without_doubtful && (
                <p>
                  Без анкет, яким не дуже віриться: {d.without_doubtful.all.k} з {d.without_doubtful.all.n}.
                </p>
              )}
              {d.intent.own && (
                <p>
                  Серед ваших людей слова дотримують {share(d.intent.own.share)}: купили {d.intent.own.bought} з {d.intent.own.promised}. Тож із усіх опитаних купили б приблизно {share(d.intent.own.from)}–{share(d.intent.own.to)}.
                </p>
              )}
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
                Посередині {Math.round(d.price.named)} грн. В анкетах завищують у середньому на {share(d.price.bias)}, тож насправді близько {Math.round(d.price.corrected)} грн.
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
              <Quiet>
                Першу версію бачили {people(v.n_a)}, другу {people(v.n_b)}.{!v.differs && ' Помітити можна лише велику різницю.'}
              </Quiet>
            </section>
          ))}
          {d.early?.length > 0 && (
            <section className="flex flex-col gap-3">
              <H>Зарано рахувати</H>
              <ul className="list-disc pl-6">
                {d.early.map((x: string) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </section>
          )}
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
            {!rows.length && !d.tested && <Soon of="links">Поки замало людей, щоб шукати зв’язки.</Soon>}
            {!rows.length && d.tested > 0 && <p>{`Певних зв’язків немає${d.has_style ? `, зі стилем одягу теж (перевірено ${d.style_tested} пар)` : ''}. Не варто ділити людей на групи силоміць.`}</p>}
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
  const { api, q, take, id } = useBlock('/book/people')
  const ours = useApi(() => api.get('/ours'), [id])
  /** Скільки з тих, чиї слова на портреті, належать до кіл, які описала команда. */
  const inCircles = (p: Loose): [string, number][] => {
    const said = new Set(p.traits.flatMap((t: Loose) => t.quotes.map((x: Loose) => x.who)))
    return (ours.data?.circles ?? []).map((c: Loose) => [c.name, c.who.filter((x: string) => said.has(x)).length]).filter(([, k]: [string, number]) => k > 0)
  }
  const { run, busy, Err } = useDo(q.reload)
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          {!d.portraits.length && <Soon of="portraits">{d.ready ? 'Портрети складаються з відповідей людей, а не з уяви.' : 'Портретів ще немає: спершу треба розібрати відповіді.'}</Soon>}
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
                        {t.guess ? <b> · здогад</b> : <span className="text-muted-foreground"> · {t.people ? people(t.people) : t.by === 'team' ? 'дописали ви, без цитат' : 'без цитат'}</span>}
                      </span>
                      {t.quotes?.length > 0 && (
                        <More title="Що сказали">
                          {t.quotes.map((x: Loose, k: number) => (
                            <Said key={k} quote={x.quote} who={x.who} />
                          ))}
                        </More>
                      )}
                      {take && (
                        <span className="flex flex-wrap gap-x-6 text-muted-foreground">
                          <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch(`/book/people/${p.id}`, { drop: i }))}>
                            Це не про них
                          </button>
                          {!t.guess && !t.quotes?.length && (
                            <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => run(() => api.patch(`/book/people/${p.id}`, { guess: i }))}>
                              Це здогад
                            </button>
                          )}
                        </span>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
              <Quiet>
                На цьому портреті — слова {people(p.people)}.
                {inCircles(p).map(([name, k]) => ` У колі «${name}» — ${k}.`)}
              </Quiet>
              {take && <EditPortrait p={p} kinds={d.kinds} busy={busy} save={(patch) => run(() => api.patch(`/book/people/${p.id}`, patch))} />}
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

/** Уточнити портрет своїми словами. Дописане лишається без цитат, і це видно. */
function EditPortrait({ p, kinds, busy, save }: { p: Loose; kinds: string[]; busy: boolean; save: (patch: Loose) => Promise<unknown> }) {
  const [name, setName] = useState(p.name)
  const [situation, setSituation] = useState(p.situation)
  const [kind, setKind] = useState(kinds[0])
  const [text, setText] = useState('')
  return (
    <More fold title="Уточнити портрет">
      <form
        className="flex max-w-xl flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault()
          void save({ name, situation, ...(text.trim() ? { add: { kind, text } } : {}) }).then(() => setText(''))
        }}
      >
        <label className="flex flex-col gap-2">
          <span className="font-bold">Як назвемо</span>
          <Input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="flex flex-col gap-2">
          <span className="font-bold">У якій ситуації ця людина</span>
          <Textarea rows={2} value={situation} onChange={(e) => setSituation(e.target.value)} />
        </label>
        <Pick label="Дописати про" value={kind} options={kinds.map((k) => [k, k])} onChange={setKind} />
        <label className="flex flex-col gap-2">
          <span className="font-bold">Що дописати</span>
          <Input value={text} onChange={(e) => setText(e.target.value)} />
          <Quiet>Цитати під цим не буде. Якщо люди такого не казали, позначте рядок як здогад.</Quiet>
        </label>
        <Button type="submit" variant="outline" className="w-fit" disabled={busy}>
          Записати
        </Button>
      </form>
    </More>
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
