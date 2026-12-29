import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import { Lines, MainButton, small, Trouble } from './bits'
import { Block } from './blocks'
import type { Settled } from './types'

/** Пів сторінки після зустрічі. Лише ухвалене, без виконавців і дат. */
export function SummaryPage() {
  const { id } = useProject()
  const n = Number(useParams().n)
  const q = useApi(() => pathApi(id).summary(n), [id, n])
  const [copied, setCopied] = useState('')
  useTitle('Підсумок')
  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  const d = q.data
  const none = !d.agreed.length && !d.check.length && !d.later.length
  return (
    <div className="flex max-w-2xl flex-col gap-10">
      <header className="flex flex-col gap-3">
        <p className="label-caps text-muted-foreground">
          {n > 8 ? 'Крок' : 'Зустріч'} {n} · {d.title}
        </p>
        <h1 className="display-1">про що домовилися</h1>
      </header>
      {none && <p className="text-lg">Рішень ще немає. Вони з’являться тут під час зустрічі.</p>}
      <Part title="Вирішили" items={d.agreed} />
      <Part title="Перевіряємо" items={d.check} />
      <Part title="Повернемося" items={d.later} />
      {d.ordered && (
        <section className="flex flex-col gap-4">
          <h2 className="font-serif text-2xl">Партія замовлена</h2>
          <Block name="batch_ordered" step={n} short />
        </section>
      )}
      <section className="flex flex-col gap-3">
        <h2 className="font-serif text-2xl">До наступної зустрічі</h2>
        <p className="text-lg">{d.after.out}</p>
        <p>Повернутися з цим: {d.after.back}</p>
        <p className="text-muted-foreground">Досить, коли {small(d.after.enough)}</p>
        {d.after.early && <p>Почати вже зараз, бо це довго: {d.after.early}</p>}
      </section>
      <div className="flex flex-wrap items-center gap-6">
        <MainButton
          onClick={() =>
            navigator.clipboard.writeText(d.copy).then(
              () => setCopied('Скопійовано. Можна вставити у ваш чат.'),
              () => setCopied('Браузер не дав скопіювати. Виділіть текст вручну.'),
            )
          }
        >
          Скопіювати
        </MainButton>
        <Link to={`/projects/${id}/steps/${n}`} className="underline underline-offset-4">
          До кроку
        </Link>
        <p role="status">{copied}</p>
      </div>
    </div>
  )
}

function Part({ title, items }: { title: string; items: Settled[] }) {
  if (!items.length) return null
  return (
    <section className="flex flex-col gap-4">
      <h2 className="font-serif text-2xl">{title}</h2>
      <dl className="flex flex-col gap-4">
        {items.map((x) => (
          <div key={x.title} className="flex flex-col gap-1">
            <dt className="font-bold">{x.title}</dt>
            {x.text && (
              <dd className="text-lg">
                <Lines text={x.text} />
              </dd>
            )}
            {x.reason && <dd className="text-muted-foreground">Чому: {x.reason}</dd>}
          </div>
        ))}
      </dl>
    </section>
  )
}
