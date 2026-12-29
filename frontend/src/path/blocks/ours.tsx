import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Loose } from '@/lib/utils'
import { plural } from '@/lib/utils'
import { Grow, MainButton, More, share } from '../bits'
import { TRUST } from '../links'
import { H, Loaded, Pick, Quiet, useBlock, useDo } from './kit'

const people = (n: number) => `${n} ${plural(n, 'людина', 'людини', 'людей')}`
const ofPeople = (k: number, n: number) => `${k} з ${n}`

type Sign = { q: string; options: string[]; must: boolean }
type Circle = { name: string; signs: Sign[] }

/** Хто з опитаних наші. Кіл може бути кілька: той самий бренд буває своїм для різних людей. */
export function Ours() {
  const { api, q, take } = useBlock('/ours')
  const { run, busy, Err } = useDo(q.reload)
  const [editing, setEditing] = useState<boolean | Circle>(false)
  return (
    <Loaded q={q}>
      {(d) =>
        editing ? (
          <Editor d={d} from={editing === true ? undefined : editing} onClose={() => setEditing(false)} save={(circles, reason) => api.put('/ours', { circles, reason }).then(q.reload).then(() => setEditing(false))} />
        ) : !d.chosen.length ? (
          <div className="flex flex-col gap-10">
            <div className="flex flex-col items-start gap-4">
              <H>{d.state === 'unknown' ? 'Ви ще не знаєте, хто ваші люди' : 'Для кого ви робите бренд?'}</H>
              <p>
                {d.state === 'unknown'
                  ? 'На старті це нормально. Поки слухайте якомога різніших людей. Коли з’явиться здогад, запишіть його тут, хоч одним рядком.'
                  : 'Можна не знати або лише здогадуватися. А ще це можуть бути зовсім різні люди: скажімо, ті, хто ходить у чорному, і ті, хто стежить за модою.'}
              </p>
              {take && (
                <div className="flex flex-wrap gap-4">
                  <MainButton onClick={() => setEditing(true)}>{d.state === 'unknown' ? 'Є здогад' : 'Записати здогад'}</MainButton>
                  {d.state !== 'unknown' && (
                    <Button variant="outline" disabled={busy} onClick={() => run(() => api.put('/ours', { circles: [], reason: '' }))}>
                      Ще не знаємо
                    </Button>
                  )}
                </div>
              )}
              <Err />
            </div>
            <Clues d={d} take={take} pick={(c) => setEditing(c)} />
          </div>
        ) : (
          <div className="flex flex-col gap-10">
            {d.in_words.length > 0 && (
              <p>
                Поки лише словами: {d.in_words.map((x: string) => `«${x}»`).join(', ')}. Щоб побачити цих людей у відповідях, скажіть, за чим їх упізнати.
              </p>
            )}
            {d.ready ? <Found d={d} /> : !d.forms && <p className="text-lg">Людей описано ще до відповідей. Так найчесніше. Коли відповіді з’являться, тут буде видно, хто прийшов.</p>}
            {!d.ready && <Clues d={d} take={take} pick={(c) => setEditing(c)} />}
            {d.reason && <Quiet>Чому саме ці люди: {d.reason}</Quiet>}
            {take && (
              <Button variant="outline" className="w-fit" onClick={() => setEditing(true)}>
                Змінити опис
              </Button>
            )}
            {d.ready && <Unheard rows={d.unheard} />}
          </div>
        )
      }
    </Loaded>
  )
}

/** За що зачепитися, коли своїх ще не знають. Це привід поговорити, а не готова відповідь. */
function Clues({ d, take, pick }: { d: Loose; take: boolean; pick: (c: Circle) => void }) {
  return (
    <>
      {d.clues.length > 0 && (
        <section className="flex flex-col gap-4">
          <H>За що можна зачепитися</H>
          <Quiet>Ці люди відповідають інакше за решту. Це ще не ваша аудиторія, а привід придивитися й поговорити.</Quiet>
          <ul className="flex flex-col gap-5">
            {d.clues.map((c: Loose) => (
              <li key={c.q + c.option} className="flex flex-col items-start gap-2 border-t border-border pt-4">
                <p className="text-lg font-bold">«{c.option}»</p>
                <p className="text-muted-foreground">{c.text}</p>
                <p>
                  {c.with.map((w: Loose) => `${w.direction} ${w.said ? 'говорять на тему' : 'відповідають'} «${w.option}»`).join('; ')}.{c.firm ? '' : ' Може бути збіг.'}
                </p>
                {take && (
                  <Button size="sm" variant="outline" onClick={() => pick({ name: c.option.slice(0, 60), signs: [{ q: c.q, options: [c.option], must: true }] })}>
                    Записати як здогад
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Unheard rows={d.unheard} />
    </>
  )
}

function Unheard({ rows }: { rows: Loose[] }) {
  if (!rows.length) return null
  return (
    <section className="flex flex-col gap-3">
      <H>Кого ви ще майже не чули</H>
      <Quiet>Може, ваші люди саме серед них. Пошукайте хоча б кількох.</Quiet>
      <ul className="list-disc pl-6">
        {rows.map((r) => (
          <li key={r.text}>
            {r.text} {r.options.join(', ')}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Found({ d }: { d: Loose }) {
  return (
    <>
      <div className="flex flex-col gap-3">
        <p className="text-lg">
          Серед {d.forms} анкет ваших людей {d.people}
          {d.circles.length > 1 && d.several > 0 ? `, з них ${d.several} ${plural(d.several, 'належить', 'належать', 'належать')} одразу до кількох кіл` : ''}. Решта — {d.outside}
          {d.unknown > 0 ? `, ще про ${d.unknown} сказати не можна: бракує відповіді` : ''}.
        </p>
        {d.share ? (
          <p>
            Серед незнайомих таких {share(d.share.share)} (якби опитати більше, вийшло б від {share(d.share.low)} до {share(d.share.high)}).
          </p>
        ) : (
          <Quiet>Незнайомих відповіло замало, щоб казати, як часто такі люди трапляються.</Quiet>
        )}
        <Honest d={d} />
      </div>
      {d.circles.map((c: Loose) => (
        <CircleView key={c.name} c={c} signs={d.chosen.find((x: Circle) => x.name === c.name)?.signs ?? []} choices={d.choices} few={d.min_people} />
      ))}
      {d.pairs.map((p: Loose) => (
        <section key={p.a + p.b} className="flex flex-col gap-3 border-t border-border pt-4">
          <H>
            {p.a} і {p.b}
          </H>
          <p>{p.both ? `В обох колах ${people(p.both)}.` : 'Спільних людей немає.'}</p>
          {p.found.length > 0 ? (
            <>
              <p>Відповідають по-різному:</p>
              <Gaps rows={p.found} left={p.a} right={p.b} />
            </>
          ) : (
            <Quiet>{p.tested ? 'Помітної різниці між ними немає. Можливо, для вашої речі це одні й ті самі люди.' : 'Людей замало, щоб порівняти ці кола між собою.'}</Quiet>
          )}
        </section>
      ))}
      {d.reach && <Reach r={d.reach} />}
      <Quiet>Довіра до висновків від цього поділу не змінюється. Сонар лише показує, хто як відповів.</Quiet>
    </>
  )
}

/** Чи було видно відповіді, коли описували людей. Це міняє вагу всього, що нижче. */
function Honest({ d }: { d: Loose }) {
  if (d.chosen_before) return <Quiet>Цих людей ви описали до того, як побачили відповіді. Тому збіг не підібраний.</Quiet>
  const wait = d.circles.filter((c: Loose) => !c.new.enough)
  return (
    <p>
      Цих людей описано вже після відповідей{d.changes > 1 ? `, опис змінювали ${d.changes} ${plural(d.changes, 'раз', 'рази', 'разів')}` : ''}.{' '}
      {wait.length ? `Тому поки це здогад. Щоб його перевірити, потрібні нові люди: ${wait.map((c: Loose) => `«${c.name}» — ще ${c.new.needed - c.new.people}`).join(', ')}.` : 'Відтоді прийшло досить нових людей, щоб його перевірити.'}
    </p>
  )
}

function CircleView({ c, signs, choices, few }: { c: Loose; signs: Sign[]; choices: Loose[]; few: number }) {
  const text = (q: string) => choices.find((x) => x.q === q)?.text ?? q
  return (
    <section className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
      <H>{c.name}</H>
      <p className="text-lg">
        {people(c.people)}
        {c.near > 0 ? `: у ${c.exact} збіглося все, у ${c.near} — частина` : ''}.{c.share ? ` Серед незнайомих таких ${share(c.share.share)}.` : ''}
        {c.known_us > 0 ? ` Вас уже знали ${c.known_us}.` : ''}
      </p>
      <ul className="list-disc pl-6 text-muted-foreground">
        {signs.map((s) => (
          <li key={s.q}>
            {text(s.q)} {s.options.join(' або ')}
            {s.must ? '' : ' (бажано)'}
          </li>
        ))}
      </ul>
      {c.few ? (
        <p>Порівнювати зарано: треба хоча б {people(few)}.</p>
      ) : (
        <>
          {c.found.length > 0 ? (
            <>
              <p className="font-bold">Чим вони інші</p>
              <Gaps rows={c.found} left={c.name} right="поза колами" />
            </>
          ) : (
            <p>Певної різниці з рештою людей не видно.</p>
          )}
          {c.weak.length > 0 && (
            <More title="Схоже на різницю, але може бути збіг">
              <Gaps rows={c.weak} left={c.name} right="поза колами" />
            </More>
          )}
        </>
      )}
      {c.idea && <Idea i={c.idea} name={c.name} />}
    </section>
  )
}

const STATE: Record<string, string> = {
  more: 'Вони хочуть цього частіше за решту.',
  less: 'Вони хочуть цього рідше за решту.',
  same: 'Різниці з рештою не видно.',
  few: 'Людей замало, щоб порівнювати.',
}

function Idea({ i, name }: { i: Loose; name: string }) {
  return (
    <div className="flex flex-col gap-2">
      <p className="font-bold">Чи купили б</p>
      <p>
        Кажуть «так» {ofPeople(i.ours.k, i.ours.n)}
        {i.rest ? `, поза колами ${ofPeople(i.rest.k, i.rest.n)}` : ''}. {STATE[i.state]} Це слова, а не покупки.
      </p>
      {i.ways.length > 1 && share(i.from) !== share(i.to) && (
        <More title={`А якщо описати «${name}» трохи інакше: від ${share(i.from)} до ${share(i.to)}`}>
          <ul className="list-disc pl-6">
            {i.ways.map((w: Loose) => (
              <li key={w.way}>
                {w.way}: {ofPeople(w.k, w.n)}
              </li>
            ))}
          </ul>
          <Quiet>Якщо числа сильно стрибають, відповідь залежить від опису, а не від людей.</Quiet>
        </More>
      )}
    </div>
  )
}

export function Gaps({ rows, left, right }: { rows: Loose[]; left: string; right: string }) {
  return (
    <ul className="flex flex-col gap-3">
      {rows.map((f, i) => (
        <li key={i}>
          «{f.option}»{!f.said && <span className="text-muted-foreground"> ({f.text})</span>}
          <br />
          {left}: {ofPeople(f.k, f.n)}, {right}: {ofPeople(f.rest_k, f.rest_n)}
        </li>
      ))}
    </ul>
  )
}

function Reach({ r }: { r: Loose }) {
  return (
    <section className="flex flex-col gap-3 border-t border-border pt-4">
      <H>Чи вистачить таких людей</H>
      <p>За вашими числами, щоб вийти в нуль, треба продавати {r.units} речей на місяць.</p>
      {r.test ? (
        <p>
          У вашій перевірці заплатили {ofPeople(r.test.did, r.test.seen)}. Виходить, щомісяця річ мають побачити {r.test.to ? `від ${r.test.from} до ${r.test.to}` : `щонайменше ${r.test.from}`} людей.
        </p>
      ) : (
        <p>
          {r.at_least ? `Навіть якби купував кожен «ваш», щомісяця вас мають побачити щонайменше ${r.at_least} людей. ` : ''}Скільки треба насправді, покаже лише перевірка, де люди платять.
        </p>
      )}
    </section>
  )
}

/** Одне коло — кілька відповідей, за якими впізнаєш людину. Запитань про вашу ідею тут немає навмисно. */
function Editor({ d, from, save, onClose }: { d: Loose; from?: Circle; save: (c: Circle[], reason: string) => Promise<unknown>; onClose: () => void }) {
  const blank = (): Circle => ({ name: '', signs: [{ q: '', options: [], must: true }] })
  const [circles, setCircles] = useState<Circle[]>(from ? [...d.chosen, from] : d.chosen.length ? d.chosen : [blank()])
  const [reason, setReason] = useState<string>(d.reason)
  const { run, busy, Err } = useDo()
  const put = (i: number, c: Circle) => setCircles(circles.map((x, k) => (k === i ? c : x)))
  const sign = (i: number, k: number, s: Partial<Sign>) => put(i, { ...circles[i], signs: circles[i].signs.map((x, n) => (n === k ? { ...x, ...s } : x)) })
  return (
    <form
      className="flex max-w-2xl flex-col gap-10"
      onSubmit={(e) => {
        e.preventDefault()
        void run(() => save(circles.map((c) => ({ ...c, signs: c.signs.filter((s) => s.q) })), reason))
      }}
    >
      <p>Запитань про вашу ідею тут немає навмисно. Якщо вибрати тих, кому вона вже подобається, вийде, що вона подобається всім.</p>
      {circles.map((c, i) => (
        <fieldset key={i} className="flex flex-col gap-6 border-t-2 border-foreground pt-4">
          <legend className="sr-only">Коло {i + 1}</legend>
          <label className="flex flex-col gap-2">
            <span className="font-bold">Як ви називаєте цих людей між собою</span>
            <Input className="h-12 text-lg" value={c.name} maxLength={60} placeholder="Ті, хто ходить у чорному" onChange={(e) => put(i, { ...c, name: e.target.value })} />
          </label>
          {c.signs.map((s, k) => {
            const chosen = d.choices.find((x: Loose) => x.q === s.q)
            return (
              <div key={k} className="flex flex-col gap-3">
                <Pick
                  label={k ? 'І ще за чим' : 'За чим їх упізнати у відповідях (можна пізніше)'}
                  value={s.q}
                  options={[['', 'ще не знаю'], ...d.choices.filter((x: Loose) => x.q === s.q || !c.signs.some((y) => y.q === x.q)).map((x: Loose) => [x.q, x.text] as [string, string])]}
                  onChange={(v) => sign(i, k, { q: v, options: [] })}
                />
                {chosen && (
                  <div role="group" aria-label={`Відповіді: ${chosen.text}`} className="flex flex-col gap-1 pl-1">
                    {chosen.options.map((o: string) => (
                      <label key={o} className="flex min-h-11 cursor-pointer items-center gap-3">
                        <input type="checkbox" className="size-5" checked={s.options.includes(o)} onChange={(e) => sign(i, k, { options: e.target.checked ? [...s.options, o] : s.options.filter((x) => x !== o) })} />
                        {o}
                      </label>
                    ))}
                    <label className="mt-2 flex min-h-11 cursor-pointer items-center gap-3 border-t border-border pt-2 font-bold">
                      <input type="checkbox" className="size-5" checked={s.must} onChange={(e) => sign(i, k, { must: e.target.checked })} />
                      Без цього людина точно не з цього кола
                    </label>
                  </div>
                )}
                {c.signs.length > 1 && (
                  <button type="button" className="w-fit cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => put(i, { ...c, signs: c.signs.filter((_, n) => n !== k) })}>
                    Прибрати цю ознаку
                  </button>
                )}
              </div>
            )
          })}
          <div className="flex flex-wrap gap-4">
            {c.signs.length < d.max_signs && c.signs.every((s) => s.q) && (
              <Button type="button" size="sm" variant="outline" onClick={() => put(i, { ...c, signs: [...c.signs, { q: '', options: [], must: false }] })}>
                Додати ознаку
              </Button>
            )}
            {(circles.length > 1 || d.chosen.length > 0) && (
              <Button type="button" size="sm" variant="ghost" onClick={() => setCircles(circles.filter((_, k) => k !== i))}>
                Прибрати коло
              </Button>
            )}
          </div>
        </fieldset>
      ))}
      {circles.length < d.max_circles && (
        <Button type="button" variant="outline" className="w-fit" onClick={() => setCircles([...circles, blank()])}>
          {circles.length ? 'Є ще інші люди' : 'Додати людей'}
        </Button>
      )}
      <label className="flex flex-col gap-2">
        <span className="font-bold">Чому саме вони</span>
        <Grow value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      {d.forms > 0 && <Quiet>Змінювати опис можна скільки завгодно. Сонар лише нагадає перевірити його на нових людях, бо за готовими відповідями легко намалювати потрібну картину.</Quiet>}
      <Err />
      <div className="flex flex-wrap gap-4">
        <MainButton type="submit" disabled={busy}>
          Зберегти
        </MainButton>
        <Button type="button" variant="outline" onClick={onClose}>
          Не змінювати
        </Button>
      </div>
    </form>
  )
}

/** Дві сторони поруч. Сонар нічого не зводить: ліворуч бажання, праворуч слова людей. */
export function Sides() {
  const { api, q, take } = useBlock('/sides')
  const { run, busy, Err } = useDo(q.reload)
  const [own, setOwn] = useState('')
  const [again, setAgain] = useState(false)
  const vision = (
    <form
      className="flex max-w-xl flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        void run(() => api.post('/sides/vision', { text: own }).then(() => setOwn('')))
      }}
    >
      <label className="flex flex-col gap-2">
        <span className="font-bold">Чого хочете ви, навіть якщо люди про це не казали</span>
        <Input className="h-12 text-lg" value={own} placeholder="Ручна вишивка на кожній речі" onChange={(e) => setOwn(e.target.value)} />
      </label>
      <Button type="submit" variant="outline" className="w-fit" disabled={busy || !own.trim()}>
        Додати
      </Button>
    </form>
  )
  return (
    <Loaded q={q}>
      {(d) => {
        const mine = take && d.items.length > 0 && (!d.opened || again)
        return (
          <div className="flex flex-col gap-10">
            {!d.items.length && <p className="text-lg">Тут поруч стануть ваші бажання і слова людей. Почніть зі своїх: додайте те, без чого це був би не ваш бренд.</p>}
            {mine && (
              <section className="flex flex-col gap-6">
                <div className="flex flex-col gap-2">
                  <H>Наскільки це важливо особисто тобі?</H>
                  <Quiet>{again ? 'Можна передумати.' : `Лишилося ${d.left}. Чужі відповіді відкриються, коли відповіси на все.`}</Quiet>
                </div>
                {d.items.map((i: Loose) => (
                  <fieldset key={i.point} className="flex flex-col gap-2 border-t border-border pt-4">
                    <legend className="float-left text-lg font-bold">{i.title}</legend>
                    {!i.own && i.point !== i.title && <p className="clear-both">{i.point}</p>}
                    <div className="clear-both flex flex-wrap gap-x-6">
                      {Object.entries(d.wishes as Record<string, string>).map(([k, t]) => (
                        <label key={k} className="flex min-h-11 cursor-pointer items-center gap-2">
                          <input type="radio" className="size-5" name={i.point} checked={i.my === Number(k)} disabled={busy} onChange={() => run(() => api.put('/sides/wishes', { point: i.point, wish: Number(k) }))} />
                          {t}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                ))}
                {again && (
                  <Button variant="outline" className="w-fit" onClick={() => setAgain(false)}>
                    Готово
                  </Button>
                )}
              </section>
            )}
            {d.opened && d.items.length > 0 && !again && <Beside d={d} />}
            {d.opened && !again && <Clashes d={d} take={take} busy={busy} drop={(id) => run(() => api.del(`/sides/clashes/${id}`))} add={(b) => run(() => api.post('/sides/clashes', b))} />}
            {take && vision}
            <Err />
            {take && d.opened && !again && d.items.length > 0 && (
              <button type="button" className="w-fit cursor-pointer underline underline-offset-4" onClick={() => setAgain(true)}>
                Змінити свої відповіді
              </button>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

function Beside({ d }: { d: Loose }) {
  const wanted = d.items.filter((i: Loose) => i.wanted)
  const heard = d.items.filter((i: Loose) => !i.own)
  const who = (n: Record<string, number>) =>
    Object.entries(n)
      .filter(([, k]) => k > 0)
      .map(([name, k]) => `${name} — ${k}`)
      .join(', ')
  return (
    <div className="flex flex-col gap-6">
      {d.ready < d.voting && (
        <p role="status">
          Відповіли {d.ready} з {d.voting}. Решта ще думає.
        </p>
      )}
      <div className="grid gap-10 md:grid-cols-2">
        <section className="flex flex-col gap-4">
          <H>Чого хочемо ми</H>
          {!wanted.length && <Quiet>Важливого не позначено.</Quiet>}
          <ul className="flex flex-col gap-5">
            {wanted.map((i: Loose) => (
              <li key={i.point}>
                <p className="text-lg font-bold">{i.title}</p>
                <p className="text-muted-foreground">
                  {Object.entries(i.wishes as Record<string, number>)
                    .map(([n, w]) => `${n}: ${d.wishes[w]}`)
                    .join('; ')}
                </p>
                <p>{i.side === 'both' ? '✓ Люди теж про це кажуть.' : i.people ? `Про це сказали лише ${people(i.people)}.` : 'Люди про це не говорили. Це не «ні» і не «так».'}</p>
                {i.apart && <p>Між собою ви тут не згодні.</p>}
              </li>
            ))}
          </ul>
        </section>
        <section className="flex flex-col gap-4">
          <H>Що кажуть люди</H>
          {!heard.length && <Quiet>Відповіді ще не розібрано.</Quiet>}
          <ul className="flex flex-col gap-5">
            {heard.map((i: Loose) => (
              <li key={i.point}>
                <p className="text-lg font-bold">{i.title}</p>
                <p className="text-muted-foreground">
                  {TRUST[i.level]} · за {i.people}
                  {i.against ? `, проти ${i.against}` : ''}
                  {who(i.circles) ? ` · ${who(i.circles)}` : ''}
                </p>
                {i.side === 'people' && <p>Для вас це поки неважливо.</p>}
              </li>
            ))}
          </ul>
        </section>
      </div>
      {d.order && (
        <p>
          {d.order.same ? 'Важливе ви всі розставили майже однаково.' : `${d.order.a} і ${d.order.b}: ${d.order.words}.`}
          {!d.order.same && d.order.about.length ? ` Найбільше розходитесь тут: ${d.order.about.map((x: string) => `«${x}»`).join(', ')}.` : ''}
        </p>
      )}
      <Quiet>Сонар не каже, чия сторона важливіша. Це ваше рішення.</Quiet>
    </div>
  )
}

function Clashes({ d, take, busy, add, drop }: { d: Loose; take: boolean; busy: boolean; add: (b: Loose) => void; drop: (id: number) => void }) {
  const [a, setA] = useState('')
  const [b, setB] = useState('')
  const [note, setNote] = useState('')
  const points = d.items.map((i: Loose) => [i.point, i.title] as [string, string])
  const words = (c: Loose) =>
    c.kind === 'circles'
      ? `«${c.a_title}»: «${c.wants}» частіше за (${c.for}), «${c.minds}» частіше проти (${c.against}).`
      : c.kind === 'split'
        ? `«${c.a_title}»: ${c.for} за, ${c.against} проти.`
        : c.kind === 'same_people'
          ? `Ті самі люди (${c.people}) хочуть «${c.a_title}», але проти «${c.b_title}».`
          : `«${c.a_title}» і «${c.b_title}»: ${c.note}`
  if (d.items.length < 2 && !d.clashes.length) return null
  return (
    <section className="flex flex-col gap-4">
      <H>Де одне заважає іншому</H>
      {d.clashes.length ? (
        <ul className="flex flex-col gap-3">
          {d.clashes.map((c: Loose, i: number) => (
            <li key={i}>
              {words(c)}
              {take && c.id && (
                <button type="button" className="ml-3 cursor-pointer text-muted-foreground underline underline-offset-4" onClick={() => drop(c.id)}>
                  Прибрати
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <Quiet>З відповідей такого не видно. Може, ви помічаєте самі?</Quiet>
      )}
      {take && points.length > 1 && (
        <More fold title="Позначити, що дві речі заважають одна одній">
          <form
            className="flex max-w-xl flex-col gap-4"
            onSubmit={(e) => {
              e.preventDefault()
              add({ a, b, note })
              setNote('')
            }}
          >
            <Pick label="Перше" value={a} options={[['', 'виберіть'], ...points]} onChange={setA} />
            <Pick label="Друге" value={b} options={[['', 'виберіть'], ...points.filter(([p]: [string, string]) => p !== a)]} onChange={setB} />
            <label className="flex flex-col gap-2">
              <span className="font-bold">Чим саме</span>
              <Input className="h-12" value={note} onChange={(e) => setNote(e.target.value)} />
            </label>
            <Button type="submit" variant="outline" className="w-fit" disabled={busy || !a || !b || !note.trim()}>
              Записати
            </Button>
          </form>
        </More>
      )}
    </section>
  )
}
