import { useEffect, useRef, useState } from 'react'
import { Spinner } from '@/components/states'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import type { Loose } from '@/lib/utils'
import { list, plural } from '@/lib/utils'
import { pathApi } from './api'
import { Grow, MainButton, More, Said, Trouble } from './bits'
import { Quiet } from './blocks/kit'

/** «Запитати»: відповідь лише з того, що сказали люди і що ви вже вирішили. */
export function AskPage() {
  const { id } = useProject()
  const api = pathApi(id)
  const q = useApi(() => api.get('/chat'), [id])
  const [text, setText] = useState('')
  const [asking, setAsking] = useState('')
  const [error, setError] = useState('')
  const busy = useRef(false)
  const end = useRef<HTMLDivElement>(null)
  useTitle('Запитати')
  const turns = q.data ? [...list<Loose>(q.data, 'messages', 'history')].sort((a, b) => a.id - b.id) : []
  useEffect(() => {
    if (turns.length || asking) end.current?.scrollIntoView({ block: 'end' })
  }, [turns.length, asking])

  const ask = async () => {
    const question = text.trim()
    if (!question || busy.current) return
    busy.current = true
    setAsking(question)
    setText('')
    setError('')
    try {
      await api.post('/chat', { question })
      await q.reload()
    } catch (e) {
      setError((e as Error).message)
      setText((now) => now || question)
    } finally {
      busy.current = false
      setAsking('')
    }
  }

  if (q.error && !q.data) return <Trouble error={q.error} onRetry={q.reload} />
  if (!q.data) return <Spinner />
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <header className="flex flex-col gap-3">
        <h1 className="display-1">запитати</h1>
        <p className="text-lg">Сонар відповідає словами ваших людей і рішеннями з книги бренду. Чого там немає, того він не знає і так і скаже.</p>
      </header>
      <div role="log" aria-live="polite" className="flex flex-col gap-10">
        {turns.map((t) => (
          <article key={t.id} className="flex flex-col gap-4 border-t border-border pt-6">
            <h2 className="font-serif text-2xl">{t.question}</h2>
            {t.insufficient_evidence && <p className="font-bold">Цього ще ніхто не говорив, тож відповідь лише часткова.</p>}
            <Answer text={t.answer} />
            {t.respondents_for > 0 && (
              <Quiet>
                Про це говорили {t.respondents_for} {plural(t.respondents_for, 'людина', 'людини', 'людей')}
              </Quiet>
            )}
            {t.citations.length > 0 && (
              <More title="Звідки це">
                {t.citations.filter((c: Loose) => c.verified).map((c: Loose, i: number) => (
                  <Said key={i} quote={c.quote} who={c.source_type === 'book' ? `Книга бренду: ${c.respondent}` : c.respondent} />
                ))}
              </More>
            )}
          </article>
        ))}
        {asking && (
          <article className="flex flex-col gap-4 border-t border-border pt-6">
            <h2 className="font-serif text-2xl">{asking}</h2>
            <Spinner label="Перечитує відповіді й книгу бренду…" />
          </article>
        )}
        <div ref={end} />
      </div>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          void ask()
        }}
      >
        <label htmlFor="ask" className="font-bold">
          {turns.length ? 'Ще запитання' : 'Що хочеш дізнатися?'}
        </label>
        <Grow
          id="ask"
          rows={2}
          className="min-h-20"
          value={text}
          placeholder="Наприклад: чого вони найбільше бояться, коли купують?"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              void ask()
            }
          }}
        />
        {error && <p role="alert">{error}</p>}
        <div className="flex flex-wrap items-center gap-6">
          <MainButton type="submit" disabled={!text.trim() || Boolean(asking)}>
            Запитати
          </MainButton>
          <Quiet>Кожна відповідь коштує кілька центів</Quiet>
        </div>
      </form>
    </div>
  )
}

/** Номери уривків із відповіді прибираємо: самі слова людей лежать під «Звідки це». */
function Answer({ text }: { text: string }) {
  const clean = text.replace(/\s*\[[^\]\n]{1,40}\]/g, '').replace(/\*\*(.+?)\*\*/g, '$1')
  return (
    <div className="flex flex-col gap-3 text-lg">
      {clean.split('\n').filter((x) => x.trim()).map((x, i) => (
        <p key={i}>{x.replace(/^- /, '• ')}</p>
      ))}
    </div>
  )
}
