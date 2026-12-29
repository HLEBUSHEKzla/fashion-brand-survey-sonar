import { useState } from 'react'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { InlineError } from '@/components/states'
import { useProject } from '@/lib/project'
import { pathApi } from './api'
import { MainButton } from './bits'

/** Перед зустріччю модель один раз порівнює відповіді. Ціна стоїть під кнопкою, до натискання. */
export function StartMeeting({ n, price, children }: { n: number; price: number; children: ReactNode }) {
  const { id } = useProject()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const start = () => {
    setBusy(true)
    pathApi(id).startMeeting(n).then(
      () => nav(`/projects/${id}/steps/${n}/meeting`),
      (e: Error) => {
        setError(e.message)
        setBusy(false)
      },
    )
  }
  return (
    <div className="flex flex-col items-start gap-3 max-sm:w-full">
      <MainButton onClick={start} disabled={busy}>
        {busy ? 'Готуємо зустріч…' : children}
      </MainButton>
      <p role="status" className="text-muted-foreground">
        {busy ? 'Порівнює ваші відповіді: де сходитеся, де ні, що помітив лише хтось один.' : price > 0 ? `Сонар порівняє ваші відповіді. Коштує приблизно $${price.toFixed(2)}` : ''}
      </p>
      <InlineError message={error} />
    </div>
  )
}
