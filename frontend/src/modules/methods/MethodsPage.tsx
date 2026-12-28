import { useState } from 'react'
import { CheckCircle2, CircleDashed, ExternalLink, Search } from 'lucide-react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { list, pick, str, type Loose } from '@/lib/utils'
import { PageHeader } from '@/components/page'
import { DataState } from '@/components/states'
import { AutoView } from '@/components/AutoView'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

export function MethodsPage() {
  const m = useApi(() => api.methods(), [])
  const items = list<Loose>(m.data, 'methods')
  const [q, setQ] = useState('')
  const shown = items.filter((x) => !q || `${str(x, 'name')} ${str(x, 'purpose')} ${str(x, 'source_title')} ${str(x, 'id')}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <>
      <PageHeader
        title="Методики"
        description="Реєстр методик, якими користується Сонар: джерело, призначення, параметри й пороги. Аналіз не виходить за межі цього списку."
        method={
          <>
            <p>Кожна аналітична операція посилається на методику з реєстру. Якщо відповідної методики немає, питання передається людині.</p>
            <p>Позначка «джерело не звірено» означає, що посилання на першоджерело ще не перевірене людиною — такі пороги варто сприймати обережно.</p>
          </>
        }
        actions={str(m.data, 'version') && <Badge variant="outline">версія реєстру {str(m.data, 'version')}</Badge>}
      />
      <div className="relative mb-6 max-w-sm">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <Input aria-label="Пошук методики" className="pl-9" placeholder="Назва, призначення або джерело" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <DataState loading={m.loading} error={m.error} empty={shown.length === 0} onRetry={m.reload} emptyTitle="Методик не знайдено" emptyHint="Реєстр порожній або фільтр нічого не знайшов.">
        <div className="grid gap-4 md:grid-cols-2">
          {shown.map((x, i) => {
            const url = str(x, 'source_url')
            const params = pick<Loose>(x, 'params')
            const thresholds = pick<Loose>(x, 'thresholds')
            return (
              <Card key={str(x, 'id') ?? i}>
                <CardContent className="flex flex-col gap-3 p-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="muted" className="font-mono">{str(x, 'id')}</Badge>
                    {pick(x, 'verified') === true ? (
                      <Badge variant="outline"><CheckCircle2 className="size-3.5" aria-hidden /> джерело звірено</Badge>
                    ) : (
                      <Badge variant="outline" className="text-muted-foreground"><CircleDashed className="size-3.5" aria-hidden /> джерело не звірено</Badge>
                    )}
                    {str(x, 'version') && <span className="text-xs text-muted-foreground">v{str(x, 'version')}</span>}
                  </div>
                  <h2 className="font-serif text-lg font-semibold leading-snug">{str(x, 'name')}</h2>
                  {str(x, 'purpose') && <p className="text-sm text-muted-foreground">{str(x, 'purpose')}</p>}
                  {(str(x, 'source_title') || url) && (
                    <p className="text-sm">
                      <span className="font-medium">Джерело: </span>
                      {url ? (
                        <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-primary hover:underline">
                          {str(x, 'source_title') ?? url} <ExternalLink className="size-3" aria-hidden />
                          <span className="sr-only">(відкриється в новій вкладці)</span>
                        </a>
                      ) : (
                        str(x, 'source_title')
                      )}
                    </p>
                  )}
                  {params && typeof params === 'object' && Object.keys(params).length > 0 && (
                    <div>
                      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Параметри</h3>
                      <AutoView data={params} />
                    </div>
                  )}
                  {thresholds && typeof thresholds === 'object' && Object.keys(thresholds).length > 0 && (
                    <div>
                      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Пороги</h3>
                      <AutoView data={thresholds} />
                    </div>
                  )}
                  {str(x, 'notes') && <p className="text-xs text-muted-foreground">Обмеження: {str(x, 'notes')}</p>}
                </CardContent>
              </Card>
            )
          })}
        </div>
      </DataState>
    </>
  )
}
