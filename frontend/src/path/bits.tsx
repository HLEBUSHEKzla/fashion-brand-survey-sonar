import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode, TextareaHTMLAttributes } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { InlineError } from '@/components/states'
import { useProject } from '@/lib/project'
import { cn } from '@/lib/utils'
import { whereTo } from './links'
import type { Hint } from './types'

/** Розкривається натисканням: докази, пояснення, приклади. */
export function More({ title, children, open }: { title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group">
      <summary className="w-fit cursor-pointer list-none font-bold [&::-webkit-details-marker]:hidden">
        <span aria-hidden className="mr-2 inline-block group-open:rotate-90">
          ▸
        </span>
        <span className="underline decoration-1 underline-offset-4">{title}</span>
      </summary>
      <div className="mt-3 flex flex-col gap-3 pl-6">{children}</div>
    </details>
  )
}

export function Said({ quote, who }: { quote: string; who?: string }) {
  return (
    <blockquote className="border-l-2 border-border pl-4">
      <p>«{quote}»</p>
      {who && <footer className="text-muted-foreground">{who}</footer>}
    </blockquote>
  )
}

/** Головна дія екрана. Рамка й колір акценту значать одне: «зараз твоя дія». */
export function Now({ title, text, children }: { title: string; text?: string; children?: ReactNode }) {
  return (
    <section aria-label="Зараз" className="flex max-w-2xl flex-col items-start gap-4 rounded-lg border-2 border-primary p-6">
      <p className="label-caps text-primary">Зараз</p>
      <h2 className="font-serif text-2xl">{title}</h2>
      {text && <p className="text-muted-foreground">{text}</p>}
      {children}
    </section>
  )
}

export function MainButton(props: React.ComponentProps<typeof Button>) {
  return <Button {...props} className={cn('bg-primary text-primary-foreground hover:bg-primary/90 max-sm:w-full', props.className)} />
}

/** Вказівка: спершу думка, а чому й звідки це відомо — натисканням. */
export function HintCard({ hint, step, onDismiss, onSeen, here }: { hint: Hint; step: number; onDismiss?: (reason: string) => Promise<void>; onSeen?: () => void; here?: boolean }) {
  const { id } = useProject()
  const [asking, setAsking] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const field = useId()
  return (
    <li className="flex gap-3">
      <span aria-hidden className="font-serif text-2xl leading-none">
        ☞
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p className="text-lg">
          <span className="sr-only">{hint.level === 'stop' ? 'Важлива вказівка: ' : 'Вказівка: '}</span>
          {hint.text}
        </p>
        {hint.quote && (
          <div className={cn('grid gap-3', hint.second_quote && 'sm:grid-cols-2')}>
            <Said quote={hint.quote} />
            {hint.second_quote && <Said quote={hint.second_quote} />}
          </div>
        )}
        {hint.note && <p className="text-muted-foreground">{hint.note}</p>}
        {hint.only_you && <p className="text-muted-foreground">Це бачиш лише ти: вказівка спирається на твою закриту відповідь.</p>}
        <div className="flex flex-wrap items-start gap-x-6 gap-y-2">
          {!here && hint.to && hint.to !== 'step' && (
            <Link to={whereTo(id, step, hint.to)} className="font-bold underline underline-offset-4">
              {hint.do || 'Подивитися'}
            </Link>
          )}
          <More title="Чому це важливо">
            <p>{hint.why}</p>
            {hint.source && <p className="text-muted-foreground">Звідки це: {hint.source}</p>}
          </More>
          {hint.to === 'step' && onSeen && (
            <button type="button" onClick={onSeen} className="cursor-pointer font-bold underline underline-offset-4">
              {hint.do || 'Зрозуміло'}
            </button>
          )}
          {onDismiss && hint.to !== 'step' && !asking && (
            <button type="button" onClick={() => setAsking(true)} className="cursor-pointer text-muted-foreground underline underline-offset-4">
              Нам так добре
            </button>
          )}
        </div>
        {asking && onDismiss && (
          <form
            className="flex max-w-xl flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              onDismiss(reason).then(
                () => setAsking(false),
                (x: Error) => setError(x.message),
              )
            }}
          >
            <label htmlFor={field}>{hint.only_you ? 'Чому? Причину теж бачитимеш лише ти.' : 'Чому? Запис лишиться в книзі, і за пів року ви згадаєте, як думали.'}</label>
            <Textarea id={field} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
            <InlineError message={error} />
            <div className="flex gap-3">
              <Button type="submit" size="sm" variant="outline">
                Прибрати вказівку
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setAsking(false)}>
                Лишити
              </Button>
            </div>
          </form>
        )}
      </div>
    </li>
  )
}

export const HINTS_ON_SCREEN = 3

/** Не більше трьох на екрані. Решта чекає під посиланням, бо довгий перелік ніхто не читає. */
export function Hints({ hints, step, onDismiss, onSeen, here, max = HINTS_ON_SCREEN }: { hints: Hint[]; step: number; onDismiss?: (code: string, reason: string) => Promise<void>; onSeen?: (code: string) => void; here?: boolean; max?: number }) {
  const [all, setAll] = useState(false)
  if (!hints.length) return null
  const shown = all ? hints : hints.slice(0, max)
  return (
    <section aria-label="Вказівки" className="flex flex-col gap-6">
      <ul className={cn('flex flex-col gap-6', !shown.length && 'hidden')}>
        {shown.map((h) => (
          <HintCard key={h.code + h.text} hint={h} step={step} here={here} onDismiss={onDismiss && ((r) => onDismiss(h.code, r))} onSeen={onSeen && (() => onSeen(h.code))} />
        ))}
      </ul>
      {hints.length > shown.length && (
        <button type="button" onClick={() => setAll(true)} className="w-fit cursor-pointer font-bold underline underline-offset-4">
          {shown.length ? 'Ще' : 'Ще вказівок:'} {hints.length - shown.length}
        </button>
      )}
    </section>
  )
}

/** Стан збереження словами. Прочитає його й той, хто не бачить екрана. */
export function SaveNote({ state, why }: { state: 'idle' | 'saving' | 'saved' | 'error'; why?: string }) {
  if (state === 'error' && why)
    return (
      <p role="status" className="min-h-6 font-bold">
        Не збереглося. {why}
      </p>
    )
  const words = { idle: '', saving: 'Зберігаємо…', saved: 'Збережено', error: 'Не збереглося. Перевір зв’язок і допиши ще слово.' }
  return (
    <p role="status" className={cn('min-h-6 text-muted-foreground', state === 'error' && 'font-bold text-foreground')}>
      {words[state]}
    </p>
  )
}

/** Зберігає під час набору. Попереднє збереження завжди закінчується раніше за наступне. */
export function useAutosave<T>(save: (v: T) => Promise<unknown>, delay = 700, same: (a: T, b: T) => boolean = () => true) {
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const [why, setWhy] = useState('')
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const queue = useRef<Promise<unknown>>(Promise.resolve())
  const waiting = useRef<{ v: T } | null>(null)
  const saveRef = useRef(save)
  saveRef.current = save
  const flush = useRef(() => {
    clearTimeout(timer.current)
    const next = waiting.current
    if (!next) return queue.current
    waiting.current = null
    setState('saving')
    queue.current = queue.current.then(() =>
      saveRef.current(next.v).then(
        () => setState(waiting.current ? 'saving' : 'saved'),
        (e: Error & { status?: number }) => {
          waiting.current ??= next
          setWhy(e.status === 422 ? e.message : '') // сервер сказав, що саме не так
          setState('error')
        },
      ),
    )
    return queue.current
  }).current
  const change = useRef((v: T) => {
    // нове значення іншого поля не має витіснити ще не збережене попереднє
    if (waiting.current && !same(waiting.current.v, v)) void flush()
    waiting.current = { v }
    clearTimeout(timer.current)
    timer.current = setTimeout(() => void flush(), delay)
  }).current
  useEffect(() => {
    // закрили вкладку чи пішли далі — дописане все одно зберігається
    const leave = () => void flush()
    window.addEventListener('pagehide', leave)
    document.addEventListener('visibilitychange', leave)
    return () => {
      window.removeEventListener('pagehide', leave)
      document.removeEventListener('visibilitychange', leave)
      leave()
    }
  }, [flush])
  return { state, why, change, flush }
}

export function Grow({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <Textarea {...props} className={cn('field-sizing-content min-h-32 text-lg', className)} />
}

/** Ціна звернення до моделі видна до натискання, а поки модель думає — що саме вона робить. */
export function ModelButton({ price, doing, children, run, variant = 'outline' }: { price?: number; doing: string; children: ReactNode; run: () => Promise<unknown>; variant?: 'outline' | 'default' }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const cost = price ? `Коштує приблизно $${price < 0.01 ? '0.01' : price.toFixed(2)}` : ''
  const go = () => {
    setBusy(true)
    setError('')
    run()
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(false))
  }
  return (
    <div className="flex flex-col items-start gap-2">
      <Button variant={variant} onClick={go} disabled={busy}>
        {busy ? 'Зачекай…' : children}
      </Button>
      <p role="status" className="text-muted-foreground">
        {[busy && doing, cost].filter(Boolean).join(' ')}
      </p>
      <InlineError message={error} />
    </div>
  )
}

export function Lines({ text }: { text: string }) {
  const rows = text.split('\n').filter((x) => x.trim())
  if (rows.length < 2) return <p>{text}</p>
  return (
    <ul className="list-disc pl-6">
      {rows.map((r, i) => (
        <li key={i}>{r}</li>
      ))}
    </ul>
  )
}

export const money = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v).toLocaleString('uk-UA')} грн`)
export const small = (v: string) => v.charAt(0).toLowerCase() + v.slice(1)
export const decimal = (v: number) => (Math.round(v * 10) / 10).toLocaleString('uk-UA')
export const share = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)}%`)

/** Помилка на екранах шляху: що сталося і що робити, без внутрішніх назв. */
export function Trouble({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex max-w-xl flex-col items-start gap-4 border-t-2 border-foreground pt-6">
      <p className="font-serif text-2xl">Не відкрилося</p>
      <p>{error.message}</p>
      {onRetry && (
        <Button variant="outline" onClick={onRetry}>
          Спробувати ще раз
        </Button>
      )}
    </div>
  )
}
