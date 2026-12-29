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
import { ModelButton, More, Said, share } from '../bits'
import { TRUST } from '../links'
import { H, Loaded, Pick, Quiet, useBlock, useDo } from './kit'
import { Soon } from './soon'

const people = (n: number) => `${n} ${plural(n, 'людина', 'людини', 'людей')}`
const studies = (c: Loose) => {
  const said = [c.supports && `${c.supports} ${plural(c.supports, 'підкріплює', 'підкріплюють', 'підкріплюють')}`, c.contradicts && `${c.contradicts} ${plural(c.contradicts, 'суперечить', 'суперечать', 'суперечать')}`].filter(Boolean)
  return c.status === 'found' && said.length ? `Дослідження: ${said.join(', ')}.` : ''
}

/** «Що сказали люди»: висновки звичайною мовою, спершу ті, на які можна спиратися. */
export function Heard() {
  const { api, q, id } = useBlock('/signals')
  const { canEdit } = useProject()
  const lit = useApi(() => api.get('/research/literature'), [id])
  const traces = useApi(() => api.sheet('traces'), [id])
  const { run, Err } = useDo(q.reload)
  const shown = ((traces.data?.data ?? []) as Loose[]).filter((t) => t.consent && t.clean && t.seen)
  return (
    <Loaded q={q}>
      {(d) =>
        !d.signals.length ? (
          <Soon of="heard">Висновки з’являться, коли відповіді людей розберуть.</Soon>
        ) : (
          <div className="flex flex-col gap-6">
            {[...d.signals]
              .sort((a: Loose, b: Loose) => b.level - a.level || b.n_respondents - a.n_respondents)
              .map((x: Loose) => {
                const checked = lit.data?.checked.find((c: Loose) => c.claims.includes(x.claim))
                const said = new Set(x.evidence.map((e: Loose) => e.respondent))
                return (
                  <article key={x.key} className="flex flex-col gap-2 border-t border-border pt-4">
                    <h3 className="text-lg font-bold">{x.title}</h3>
                    <p>{x.claim}</p>
                    <Quiet>
                      {TRUST[x.level]} · {people(x.n_respondents)}
                      {x.own_only ? ' · незнайомих серед них немає' : ''}
                    </Quiet>
                    {checked && studies(checked) && (
                      <p>
                        <Link to={`/projects/${id}/steps/2/work/literature`} className="underline underline-offset-4">
                          {studies(checked)}
                        </Link>
                      </p>
                    )}
                    <More title="Що саме сказали">
                      {x.evidence.slice(0, 4).map((e: Loose, i: number) => (
                        <Said key={i} quote={e.quote} who={e.respondent} />
                      ))}
                      {x.counter_evidence.length > 0 && <p className="font-bold">І протилежне</p>}
                      {x.counter_evidence.slice(0, 3).map((e: Loose, i: number) => (
                        <Said key={i} quote={e.quote} who={e.respondent} />
                      ))}
                      {shown
                        .filter((t) => said.has(t.person))
                        .map((t, i) => (
                          <p key={i}>
                            {t.person}: крім слів, є {t.kind === 'order' ? 'останнє замовлення' : 'речі з шафи'}. Видно: {t.seen}.
                          </p>
                        ))}
                    </More>
                    <Belief x={x} kinds={d.kinds} canEdit={canEdit} onKind={(kind) => run(() => api.put(`/signals/${x.id}/kind`, { kind }))} />
                  </article>
                )
              })}
            <Err />
            <Deeds />
          </div>
        )
      }
    </Loaded>
  )
}

/** Чому саме стільки довіри: що це за твердження, чого йому бракує і скільки помилок воно витримає. */
function Belief({ x, kinds, canEdit, onKind }: { x: Loose; kinds: Record<string, string>; canEdit: boolean; onKind: (k: string) => void }) {
  const m = x.margin
  const s = x.sensitivity
  return (
    <More title="Наскільки цьому вірити">
      <p>
        {x.kind_label ? `Це ${x.kind_label}. ` : ''}
        {x.ceiling && x.level < 4 ? (x.level >= x.ceiling.level ? `Вище не підняти, бо ${x.ceiling.reason}.` : 'Щоб спиратися впевненіше, треба почути більше людей і не лише в анкеті.') : ''}
      </p>
      {m?.people > 0 && (
        <p>
          Висновок ослабне, якщо помилилися {m.people} з {m.of}.
        </p>
      )}
      {s && <p>{s.changed ? `Без анкет, яким не дуже віриться, лишається ${people(s.n_respondents)}, і висновок слабший.` : 'Без анкет, яким не дуже віриться, висновок той самий.'}</p>}
      {canEdit && (
        <div className="max-w-sm">
          <Pick label="Про що це твердження" value={x.claim_kind} options={Object.entries(kinds)} onChange={onKind} />
        </div>
      )}
    </More>
  )
}

const EMPTY = { claim: '', rung: '6', what: '', p0: '', p1: '', audience: 'strangers', one: false }

/** Перевірка вчинком: поріг пишуть до того, як побачили людей. */
export function Deeds() {
  const { api, q, take, id } = useBlock<Loose[]>('/behavior-tests')
  const sig = useApi(() => pathApi(id).get('/signals'), [id])
  const { run, busy, Err } = useDo(q.reload)
  const [f, setF] = useState(EMPTY)
  const claims: Loose[] = sig.data?.signals ?? []
  if (!claims.length && !q.data?.length) return null
  const rungs = Object.entries((sig.data?.rungs ?? {}) as Record<string, string>).filter(([k]) => Number(k) >= 3)
  const claim = claims.find((c) => c.claim === f.claim) ?? claims[0]
  const [low, high] = [toNumber(f.p0), toNumber(f.p1)]
  const ready = f.what.trim().length > 4 && low > 0 && high > low && high < 100
  return (
    <Loaded q={q}>
      {(d) => (
        <section className="flex flex-col gap-4">
          <H>Перевірити вчинком</H>
          {d.map((t) => (
            <Deed key={t.id + (t.done_at ?? '')} t={t} take={take} onSave={(seen, did, note) => run(() => api.put(`/behavior-tests/${t.id}/result`, { seen, did, note }))} />
          ))}
          {take && (
            <More fold title="Додати перевірку">
              <form
                className="flex max-w-xl flex-col gap-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  void run(() =>
                    api
                      .post('/behavior-tests', { claim: claim?.claim, rung: Number(f.rung), what: f.what, p0: low / 100, p1: high / 100, audience: f.audience, one_detail: f.one })
                      .then(() => setF(EMPTY)),
                  )
                }}
              >
                <Pick label="Що перевіряємо" value={claim?.claim ?? ''} onChange={(v) => setF({ ...f, claim: v })} options={claims.map((c) => [c.claim, c.title])} />
                <Pick label="Що людина має зробити" value={f.rung} onChange={(rung) => setF({ ...f, rung })} options={rungs} />
                <label className="flex flex-col gap-2">
                  <span className="font-bold">Що саме покажете і де</span>
                  <Input value={f.what} onChange={(e) => setF({ ...f, what: e.target.value })} />
                </label>
                <Pick label="Кому" value={f.audience} onChange={(audience) => setF({ ...f, audience })} options={[['strangers', 'незнайомим'], ['own', 'тим, хто нас знає']]} />
                <div className="flex flex-wrap gap-6">
                  <label className="flex flex-col gap-2">
                    <span className="font-bold">Провал, якщо менше ніж</span>
                    <span className="flex items-center gap-2">
                      <Input className="w-24" inputMode="decimal" value={f.p0} onChange={(e) => setF({ ...f, p0: e.target.value })} />%
                    </span>
                  </label>
                  <label className="flex flex-col gap-2">
                    <span className="font-bold">Сподіваємось на</span>
                    <span className="flex items-center gap-2">
                      <Input className="w-24" inputMode="decimal" value={f.p1} onChange={(e) => setF({ ...f, p1: e.target.value })} />%
                    </span>
                  </label>
                </div>
                <Quiet>Запишіть до початку: числа, вигадані після результату, нічого не доводять. З них Сонар порахує, скільком людям це показати.</Quiet>
                {claim?.claim_kind === 'cause' && (
                  <label className="flex items-start gap-3">
                    <input type="checkbox" className="mt-1 size-5 accent-primary" checked={f.one} onChange={(e) => setF({ ...f, one: e.target.checked })} />
                    <span>Речі різняться лише однією деталлю. Інакше покупка не пояснить, чому купили.</span>
                  </label>
                )}
                <Button type="submit" variant="outline" className="w-fit" disabled={busy || !ready}>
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

function Deed({ t, take, onSave }: { t: Loose; take: boolean; onSave: (seen: number, did: number, note: string) => void }) {
  const [seen, setSeen] = useState(String(t.seen ?? ''))
  const [did, setDid] = useState(String(t.did ?? ''))
  const [note, setNote] = useState('')
  const changed = seen !== String(t.seen ?? '') || did !== String(t.did ?? '')
  return (
    <div className="flex flex-col gap-2 border-t border-border pt-4">
      <p>{t.what}</p>
      <Quiet>
        Провал, якщо менше за {share(t.p0)}
        {t.p1 ? `, сподіваємось на ${share(t.p1)}` : ''}. Показати щонайменше {people(t.planned)}. {t.outcome_label[0].toUpperCase() + t.outcome_label.slice(1)}.
      </Quiet>
      {t.note && <p className="whitespace-pre-line">{t.note}</p>}
      {take && (
        <form
          className="flex flex-wrap items-end gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            onSave(Number(seen), Number(did), note)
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
          {t.done_at && changed && (
            <label className="flex min-w-48 flex-1 flex-col gap-1">
              Чому змінюєте
              <Input value={note} onChange={(e) => setNote(e.target.value)} />
            </label>
          )}
          <Button type="submit" variant="outline" disabled={!seen || !did || !changed}>
            Записати
          </Button>
        </form>
      )}
    </div>
  )
}

const FOUND: Record<string, string> = { supports: 'За', contradicts: 'Проти', mixed: 'І так, і ні' }
const MEASURED: Record<string, string> = { deeds: 'Міряли вчинки', words: 'Міряли слова', unknown: 'Що саме міряли, з анотації не видно' }

/** Що кажуть дослідження про найхиткіші припущення. Вони не піднімають довіру до ваших висновків. */
export function Literature() {
  const { api, q, take } = useBlock('/research/literature')
  return (
    <Loaded q={q}>
      {(d) => (
        <div className="flex flex-col gap-8">
          <Quiet>{d.note}</Quiet>
          {!d.ready && <Soon of="literature">Пошук відкриється, коли відповіді людей розібрано й висновки збережено: інакше чужі слова вплинули б на них.</Soon>}
          {d.checked.map((c: Loose, i: number) => (
            <article key={i} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
              <h2 className="text-lg font-bold">{c.target}</h2>
              <p>{studies(c) || `${c.status_label[0].toUpperCase()}${c.status_label.slice(1)}.`}</p>
              {c.reasons?.length > 0 && <p>Чому у вас могло вийти інакше: {c.reasons.join('; ')}.</p>}
              {c.sources.length > 0 && (
                <More title="Джерела">
                  {c.sources.map((s: Loose) => (
                    <Source key={s.doi || s.url} s={s} />
                  ))}
                </More>
              )}
              {c.cheapest && <p>Як перевірити у своїх: {c.cheapest}.</p>}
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

function Source({ s }: { s: Loose }) {
  const about = [s.country, s.sample, s.goods].filter(Boolean).join(', ')
  return (
    <div className="flex flex-col gap-1">
      <p>
        {FOUND[s.stance] && <b>{FOUND[s.stance]}: </b>}
        {s.finding}
      </p>
      <p>
        <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
          {s.title}
        </a>
        , {[s.venue, s.year].filter(Boolean).join(' ')}
      </p>
      <Quiet>
        {about ? `${about[0].toUpperCase()}${about.slice(1)}. ` : 'Де й кого досліджували, не вказано. '}
        {MEASURED[s.measured] ?? MEASURED.unknown}. Прочитано {s.read === 'анотація' ? 'лише анотацію' : 'весь текст'}.{s.funders?.length > 0 && ` Платили: ${s.funders.join(', ')}.`} {s.why_similar}
        {!s.counts && s.stance === 'contradicts' && ' Надто далеко від вашого випадку, тому на довіру не впливає.'}
      </Quiet>
    </div>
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
              {h.wrong_if && <p>Хибне, якщо: {h.wrong_if}</p>}
              {h.heard.map((x: Loose) => (
                <More key={x.key} title={`Що сказали: ${people(x.people)}`}>
                  <Quiet>{x.best_rung >= 5 ? 'Тут уже є вчинки, а не лише слова.' : x.best_rung >= 3 ? 'Крім слів, є сліди або вибір між речами.' : 'Поки це лише слова.'}</Quiet>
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
                <div className="flex max-w-xl flex-col gap-4 text-base">
                  <Pick
                    label="Якщо це неправда, то"
                    value={String(h.importance)}
                    options={[['1', 'мало що зміниться'], ['2', 'доведеться щось переробити'], ['3', 'усе розсиплеться']]}
                    onChange={(v) => run(() => api.put(`/assumptions/${h.id}`, { importance: Number(v) }))}
                  />
                  <WrongIf value={h.wrong_if} save={(wrong_if) => run(() => api.put(`/assumptions/${h.id}`, { wrong_if }))} />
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

function WrongIf({ value, save }: { value: string; save: (v: string) => void }) {
  const [text, setText] = useState(value)
  return (
    <More fold title={value ? 'Змінити, що довело б помилку' : 'Яка відповідь людей довела б, що ви помилилися?'}>
      <form
        className="flex flex-wrap items-end gap-4"
        onSubmit={(e) => {
          e.preventDefault()
          save(text)
        }}
      >
        <label className="flex min-w-60 flex-1 flex-col gap-2">
          <span className="sr-only">Відповідь, яка довела б помилку</span>
          <Input value={text} placeholder="менше третини незнайомих скаже, що це їм болить" onChange={(e) => setText(e.target.value)} />
        </label>
        <Button type="submit" variant="outline" disabled={text === value}>
          Записати
        </Button>
      </form>
    </More>
  )
}
