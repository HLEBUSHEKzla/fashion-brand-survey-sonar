import { useState } from 'react'
import { Check, ChevronDown, FlaskConical, Pencil, Users, X } from 'lucide-react'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Field } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { EvidenceBadge, FragileBadge, VerdictBadge } from '@/components/evidence'
import { Quote, sourceTypeLabel } from '@/components/quote'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { api } from '@/lib/api'
import { useProject } from '@/lib/project'
import { cn, formatDate, num, pick, str } from '@/lib/utils'
import type { Signal } from './model'

export const QUADRANTS: Record<string, { label: string; hint: string }> = {
  core: { label: 'Важливо і підходить бренду', hint: 'часто болить і збігається з ДНК' },
  give_up: { label: 'Важливо, але не про наш бренд', hint: 'людям важливо, ДНК бренду не відповідає' },
  niche: { label: 'Підходить бренду, важливо меншості', hint: 'збігається з ДНК, але згадує небагато людей' },
  drop: { label: 'Менш важливо і не про нас', hint: 'рідко і не збігається з ДНК' },
  unknown: { label: 'Недостатньо даних', hint: 'немає ДНК бренду або оцінки важливості' },
}
const BRAND_FIT: Record<string, string> = { core: 'ядро ДНК бренду', compatible: 'сумісне з ДНК', conflict: 'суперечить ДНК', unknown: 'відповідність ДНК невідома' }
const KANO: Record<string, string> = { M: 'обов’язкова (M)', O: 'лінійна (O)', A: 'приваблива (A)', I: 'байдужа (I)', R: 'зворотна (R)', Q: 'сумнівна (Q)' }
const REVIEW: Record<string, { label: string; cls: string }> = {
  accepted: { label: 'прийнято командою', cls: 'text-[var(--ev-behavior-fg)]' },
  changed: { label: 'змінено командою', cls: 'text-primary' },
  rejected: { label: 'відхилено командою', cls: 'text-destructive' },
}
const BEHAVIOR_KIND: Record<string, string> = { preorder: 'передзамовлення', clicks: 'кліки на лендингу', waitlist: 'лист очікування', sales: 'продажі' }

const CONF_CLS: Record<string, string> = {
  висока: 'text-[var(--ev-behavior-fg)]',
  помірна: 'text-primary',
  низька: 'text-[var(--ev-signal-fg)]',
  'дуже низька': 'text-destructive',
}
const CONF_COMPONENT: Record<string, string> = {
  methodology: 'Методичні обмеження',
  method: 'Методичні обмеження',
  coherence: 'Узгодженість',
  adequacy: 'Достатність даних',
  relevance: 'Релевантність',
}

const pct = (v?: number) => (v === undefined ? '—' : `${Math.round(v * 100)}%`)

function H4({ children }: { children: React.ReactNode }) {
  return <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{children}</h4>
}

/** Картка сигналу: теза завжди з походженням — цитати «за» і «проти» видно одразу. */
export function SignalCard({ s, compact = false, onChanged }: { s: Signal; defaultOpen?: boolean; compact?: boolean; onChanged?: () => void }) {
  const { id: projectId, canEdit } = useProject()
  const [open, setOpen] = useState(false)
  const [reviewMode, setReviewMode] = useState<null | 'accepted' | 'changed' | 'rejected'>(null)
  const [behaviorOpen, setBehaviorOpen] = useState(false)
  const panelId = `sig-${s.id}-details`
  const review = s.review
  const reviewStatus = str(review, 'status')
  const cc = s.counterCheck
  const sens = s.sensitivity

  return (
    <Card className="flex flex-col">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <EvidenceBadge level={s.level} />
          {s.confidence?.label && (
            <Badge variant="outline" className={CONF_CLS[s.confidence.label] ?? ''} title="Довіра до висновку (за мотивами GRADE-CERQual): методичні обмеження, узгодженість, достатність і релевантність даних">
              довіра: {s.confidence.label}
            </Badge>
          )}
          <VerdictBadge verdict={s.verdict} />
          {s.fragile && <FragileBadge />}
          {reviewStatus && REVIEW[reviewStatus] && (
            <Badge variant="outline" className={REVIEW[reviewStatus].cls} title={[str(review, 'note'), str(review, 'by'), formatDate(str(review, 'at'))].filter(Boolean).join(' · ')}>
              {REVIEW[reviewStatus].label}
            </Badge>
          )}
          <span className="ml-auto font-mono text-xs text-muted-foreground">{s.id}</span>
        </div>
        <h3 className="font-serif text-lg font-semibold leading-snug">{s.title}</h3>
        {s.description && <p className="text-sm text-muted-foreground">{s.description}</p>}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
          {s.share?.k !== undefined && s.share?.n !== undefined ? (
            <span className="inline-flex items-center gap-1" title="Інтервал Вілсона, 95%. Це частка людей у цьому дослідженні, а не оцінка ринку.">
              <Users className="size-3.5" aria-hidden /> {s.share.k} з {s.share.n} респонд. ({pct(s.share.value)}, 95% ДІ {pct(s.share.low)}–{pct(s.share.high)}) — частка у вибірці, не на ринку
            </span>
          ) : (
            s.respondents !== undefined && (
              <span className="inline-flex items-center gap-1">
                <Users className="size-3.5" aria-hidden /> {s.respondents} респонд.
              </span>
            )
          )}
          {s.theme && <span>тема {s.theme}</span>}
          {s.sourceTypes.length > 0 && <span>джерела: {s.sourceTypes.map(sourceTypeLabel).join(', ')}</span>}
          {s.topicModelSupport !== undefined && <span>тематична модель: {s.topicModelSupport ? 'підтримує' : 'не підтримує'}</span>}
          {s.agreed !== undefined && (
            <span title="Скільки людей обидва незалежні кодувальники віднесли до цієї теми; нижче порогу — може бути шумом">
              обидва кодувальники зійшлися на {s.agreed} людях{s.noiseFloor !== undefined && `, поріг шуму ${s.noiseFloor}`}
            </span>
          )}
          {s.next?.distinct === false && <span className="text-[var(--ev-signal-fg)]">різниця з наступною темою{s.next.key && ` (${s.next.key})`} в межах випадковості</span>}
          {s.top?.frequency !== undefined && (
            <span title="Бутстреп: частка повторних вибірок респондентів, у яких тема лишається в топі">
              у топ-{s.top.k ?? '?'} у {pct(s.top.frequency)} повторних вибірок
            </span>
          )}
        </div>
      </CardHeader>

      <CardContent className="flex flex-col gap-5">
        {/* Походження: завжди видно */}
        <div className="grid gap-5 md:grid-cols-2">
          <div>
            <H4>За — {s.quotesFor.length} цит.</H4>
            {s.quotesFor.length ? <QuoteList quotes={s.quotesFor} tone="for" limit={compact ? 1 : 3} /> : <p className="text-sm text-destructive">Дослівних цитат «за» немає — тезу нема на чому перевірити.</p>}
            {s.weakEvidence ? <p className="mt-2 text-xs text-muted-foreground">Ще {s.weakEvidence} цит. з відповідей на навідні питання — у рівень не враховано.</p> : null}
          </div>
          <div>
            <H4>Проти — {s.quotesAgainst.length} цит.</H4>
            {s.quotesAgainst.length ? (
              <QuoteList quotes={s.quotesAgainst} tone="against" limit={compact ? 1 : 3} />
            ) : cc?.searched === false ? (
              <p className="text-sm text-[var(--ev-signal-fg)]">Спростувань ще не шукали.</p>
            ) : cc ? (
              <p className="text-sm text-muted-foreground">
                Шукали серед {cc.fragments ?? '?'} фрагментів {cc.respondents ?? '?'} людей, протилежного досвіду не знайшли.
              </p>
            ) : (
              <p className="text-sm text-muted-foreground">Протилежних цитат немає; невідомо, чи їх шукали.</p>
            )}
          </div>
        </div>

        {!compact && s.confidence && s.confidence.concerns.length > 0 && (
          <div>
            <H4>Довіра до висновку (за мотивами CERQual): {s.confidence.label}</H4>
            <ul className="space-y-1 text-sm">
              {s.confidence.concerns.map((c, i) => (
                <li key={i} className={c.serious ? 'font-medium text-[var(--ev-signal-fg)]' : 'text-muted-foreground'}>
                  {c.serious && <span className="sr-only">Серйозне застереження: </span>}
                  {CONF_COMPONENT[c.component] ?? (c.component.charAt(0).toUpperCase() + c.component.slice(1))}: {c.reason}
                  {c.serious && ' (серйозно)'}
                </li>
              ))}
            </ul>
          </div>
        )}

        {sens && (
          <p className="text-sm">
            <span className="font-medium">Чутливість: </span>
            {pick(sens, 'changed') === true ? (
              <span className="text-[var(--ev-signal-fg)]">
                без {num(sens, 'excluded') ?? 'сумнівних'} сумнівних анкет рівень був би «{str(sens, 'level_label')}».
              </span>
            ) : (
              <span className="text-muted-foreground">без {num(sens, 'excluded') ?? 0} сумнівних анкет рівень не змінюється.</span>
            )}
          </p>
        )}

        {!compact && (
          <>
            {(s.jtbd || (s.kanoPrelim && s.kanoPrelim !== 'unknown') || s.brandFit || s.quadrant || s.wave2 || s.behavior) && (
              <dl className="grid gap-x-6 gap-y-2 text-sm md:grid-cols-2">
                {s.jtbd && (
                  <div className="md:col-span-2">
                    <dt className="inline font-medium">Робота (JTBD): </dt>
                    <dd className="inline text-muted-foreground">{s.jtbd}</dd>
                  </div>
                )}
                {s.kanoPrelim && s.kanoPrelim !== 'unknown' && (
                  <div>
                    <dt className="inline font-medium">Кано, попередньо: </dt>
                    <dd className="inline text-muted-foreground">{KANO[s.kanoPrelim] ?? s.kanoPrelim} — за мовою відповідей; перевіряється анкетою другої хвилі</dd>
                  </div>
                )}
                {s.brandFit && (
                  <div>
                    <dt className="inline font-medium">ДНК бренду: </dt>
                    <dd className="inline text-muted-foreground">
                      {BRAND_FIT[s.brandFit.verdict ?? ''] ?? s.brandFit.verdict}
                      {s.brandFit.reason && ` — ${s.brandFit.reason}`}
                    </dd>
                  </div>
                )}
                {s.quadrant && QUADRANTS[s.quadrant] && (
                  <div>
                    <dt className="inline font-medium">Матриця: </dt>
                    <dd className="inline text-muted-foreground">{QUADRANTS[s.quadrant].label}</dd>
                  </div>
                )}
                {s.wave2 && (
                  <div>
                    <dt className="inline font-medium">Друга хвиля: </dt>
                    <dd className="inline text-muted-foreground">
                      {str(s.wave2, 'finding')}
                      {num(s.wave2, 'n') !== undefined && ` (n = ${num(s.wave2, 'n')})`}
                      {str(s.wave2, 'effect') && ` · ${str(s.wave2, 'effect')}`}
                    </dd>
                  </div>
                )}
                {s.behavior && (
                  <div>
                    <dt className="inline font-medium">Поведінковий тест: </dt>
                    <dd className="inline text-muted-foreground">
                      {BEHAVIOR_KIND[str(s.behavior, 'kind') ?? ''] ?? str(s.behavior, 'kind')}, n = {num(s.behavior, 'n') ?? '?'} — {pick(s.behavior, 'passed') === true ? 'поріг пройдено' : 'поріг не пройдено'}
                      {str(s.behavior, 'description') && `. ${str(s.behavior, 'description')}`}
                    </dd>
                  </div>
                )}
              </dl>
            )}

            {s.priority !== undefined && (
              <p className="text-xs text-muted-foreground">
                Пріоритет {Number.isInteger(s.priority) ? s.priority : s.priority.toFixed(1)} — евристика для сортування, не наукова оцінка
                {s.formula && <>: {s.formula}</>}.
              </p>
            )}

            <button
              type="button"
              className="inline-flex w-fit cursor-pointer items-center gap-1 text-sm font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-ring"
              aria-expanded={open}
              aria-controls={panelId}
              onClick={() => setOpen((v) => !v)}
            >
              <ChevronDown className={cn('size-4 transition-transform', open && 'rotate-180')} aria-hidden />
              {open ? 'Сховати перевірки' : 'Як перевіряли: рівень, стійкість, скептик, реакції'}
            </button>
            {open && <Details s={s} id={panelId} />}

            {canEdit && (
              <div className="flex flex-wrap gap-2 border-t border-border pt-3">
                <span className="mr-auto self-center text-xs text-muted-foreground">Перевірка людиною:</span>
                <Button size="sm" variant="outline" onClick={() => setReviewMode('accepted')}>
                  <Check aria-hidden /> Прийняти
                </Button>
                <Button size="sm" variant="outline" onClick={() => setReviewMode('changed')}>
                  <Pencil aria-hidden /> Змінити формулювання
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setReviewMode('rejected')}>
                  <X aria-hidden /> Відхилити
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setBehaviorOpen(true)}>
                  <FlaskConical aria-hidden /> Записати поведінковий тест
                </Button>
              </div>
            )}
          </>
        )}
      </CardContent>
      {reviewMode && <ReviewDialog projectId={projectId} s={s} mode={reviewMode} onClose={() => setReviewMode(null)} onDone={() => onChanged?.()} />}
      {behaviorOpen && <BehaviorDialog projectId={projectId} s={s} onClose={() => setBehaviorOpen(false)} onDone={() => onChanged?.()} />}
    </Card>
  )
}

function Details({ s, id }: { s: Signal; id: string }) {
  return (
    <div id={id} className="flex flex-col gap-5 border-t border-border pt-4">
      {s.reasons.length > 0 && (
        <div>
          <H4>Чому такий рівень</H4>
          <ul className="list-disc space-y-0.5 pl-5 text-sm">
            {s.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="grid gap-5 md:grid-cols-2">
        <div>
          <H4>Стійкість (аналіз «без одного»)</H4>
          <p className="text-sm">
            {s.fragile
              ? s.topKFragile
                ? 'Крихкий: без одного респондента склад топу змінюється.'
                : 'Крихкий: висновок надто залежить від одного джерела.'
              : s.survivesEachRemoval === false
                ? 'Не витримує прибирання одного з респондентів.'
                : 'Тримається без будь-якого одного респондента.'}
            {s.topRespondent && s.topShare !== undefined && (
              <span className="block text-muted-foreground">
                Найбільший внесок: {s.topRespondent} — {Math.round(s.topShare * 100)}% доказів (поріг крихкості — понад 50%).
              </span>
            )}
            {s.robustnessNote && <span className="block text-muted-foreground">{s.robustnessNote}</span>}
            {s.counterShare !== undefined && <span className="block text-muted-foreground">Частка протидоказів: {Math.round(s.counterShare * 100)}%.</span>}
          </p>
        </div>
        <div>
          <H4>Скептик</H4>
          <div className="flex flex-col gap-1 text-sm">
            <VerdictBadge verdict={s.verdict} />
            {s.verdictNote && <p className="text-muted-foreground">{s.verdictNote}</p>}
          </div>
        </div>
      </div>
      {(s.verification.length > 0 || s.altExplanations.length > 0) && (
        <div className="grid gap-5 md:grid-cols-2">
          {s.verification.length > 0 && (
            <div>
              <H4>Перевірочні питання скептика</H4>
              <dl className="space-y-1.5 text-sm">
                {s.verification.map((v, i) => (
                  <div key={i}>
                    <dt className="font-medium">{v.question}</dt>
                    <dd className="text-muted-foreground">{v.answer}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
          {s.altExplanations.length > 0 && (
            <div>
              <H4>Альтернативні пояснення</H4>
              <ul className="list-disc space-y-0.5 pl-5 text-sm">
                {s.altExplanations.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
      {s.unknowns.length > 0 && (
        <div>
          <H4>Що ще невідомо</H4>
          <ul className="list-disc space-y-0.5 pl-5 text-sm">
            {s.unknowns.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      {s.reactions.length > 0 && (
        <div>
          <H4>Можливі реакції та їхні наслідки (вирішує команда)</H4>
          <ul className="space-y-1 text-sm">
            {s.reactions.map((r, i) => (
              <li key={i}>
                <span className="font-medium">{r.label}</span>
                {r.consequence && <span className="text-muted-foreground"> — {r.consequence}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function ReviewDialog({ projectId, s, mode, onClose, onDone }: { projectId: string; s: Signal; mode: 'accepted' | 'changed' | 'rejected'; onClose: () => void; onDone: () => void }) {
  const [title, setTitle] = useState(s.title)
  const [claim, setClaim] = useState(s.description ?? '')
  const titles = { accepted: 'Прийняти сигнал', changed: 'Змінити формулювання сигналу', rejected: 'Відхилити сигнал' }
  return (
    <ConfirmDialog
      title={`${titles[mode]} ${s.id}`}
      description={mode === 'rejected' ? 'Сигнал лишиться в історії з позначкою і причиною — це видно у звіті.' : 'Рішення і причина потрапляють у звіт.'}
      confirmLabel={titles[mode].split(' ')[0]}
      destructive={mode === 'rejected'}
      askReason="Причина або коментар"
      onConfirm={async (note) => {
        await api.reviewSignal(projectId, s.dbId ?? s.id, { status: mode, note, ...(mode === 'changed' ? { title: title.trim(), claim: claim.trim() } : {}) })
        onDone()
      }}
      onClose={onClose}
    >
      {mode === 'changed' && (
        <>
          <Field label="Назва" htmlFor={`rv-t-${s.id}`}>
            <Input id={`rv-t-${s.id}`} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="Теза" htmlFor={`rv-c-${s.id}`}>
            <Textarea id={`rv-c-${s.id}`} value={claim} onChange={(e) => setClaim(e.target.value)} />
          </Field>
        </>
      )}
    </ConfirmDialog>
  )
}

function BehaviorDialog({ projectId, s, onClose, onDone }: { projectId: string; s: Signal; onClose: () => void; onDone: () => void }) {
  const [kind, setKind] = useState('preorder')
  const [description, setDescription] = useState('')
  const [n, setN] = useState('')
  const [passed, setPassed] = useState('yes')
  return (
    <ConfirmDialog
      title={`Поведінковий тест для ${s.id}`}
      description="Лише поведінка (гроші, кліки, запис у лист очікування) може підняти сигнал до рівня «перевірено поведінкою». Поріг успіху має бути записаний до тесту."
      confirmLabel="Записати"
      onConfirm={async () => {
        const nn = Number(n)
        if (!description.trim() || !Number.isFinite(nn) || nn <= 0) throw new Error('Опишіть тест і вкажіть кількість людей')
        await api.recordBehavior(projectId, s.dbId ?? s.id, { kind, description: description.trim(), n: nn, passed: passed === 'yes' })
        onDone()
      }}
      onClose={onClose}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Тип тесту" htmlFor={`bh-k-${s.id}`}>
          <Select id={`bh-k-${s.id}`} value={kind} onValueChange={setKind} options={Object.entries(BEHAVIOR_KIND).map(([value, label]) => ({ value, label }))} />
        </Field>
        <Field label="Скільки людей" htmlFor={`bh-n-${s.id}`}>
          <Input id={`bh-n-${s.id}`} type="number" min={1} value={n} onChange={(e) => setN(e.target.value)} />
        </Field>
      </div>
      <Field label="Що робили і який був поріг" htmlFor={`bh-d-${s.id}`} hint="Напр.: «Лендинг з передзамовленням, 400 переходів, поріг — 3% оплат; оплатили 18».">
        <Textarea id={`bh-d-${s.id}`} value={description} onChange={(e) => setDescription(e.target.value)} />
      </Field>
      <Field label="Результат" htmlFor={`bh-p-${s.id}`}>
        <Select
          id={`bh-p-${s.id}`}
          value={passed}
          onValueChange={setPassed}
          options={[
            { value: 'yes', label: 'Поріг пройдено' },
            { value: 'no', label: 'Поріг не пройдено' },
          ]}
        />
      </Field>
    </ConfirmDialog>
  )
}

export function QuoteList({ quotes, tone, limit = 3 }: { quotes: unknown[]; tone: 'for' | 'against' | 'neutral'; limit?: number }) {
  const [all, setAll] = useState(false)
  const shown = all ? quotes : quotes.slice(0, limit)
  return (
    <div className="flex flex-col gap-3">
      {shown.map((q, i) => (
        <Quote key={i} q={q} tone={tone} />
      ))}
      {quotes.length > limit && (
        <button type="button" onClick={() => setAll((v) => !v)} className="w-fit cursor-pointer text-sm text-primary hover:underline focus-visible:outline-2 focus-visible:outline-ring" aria-expanded={all}>
          {all ? 'Згорнути' : `Показати всі ${quotes.length}`}
        </button>
      )}
    </div>
  )
}

