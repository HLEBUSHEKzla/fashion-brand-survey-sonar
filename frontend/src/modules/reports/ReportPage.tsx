import { useState, type MouseEvent } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Download, Printer, RotateCw, Table2 } from 'lucide-react'
import { api, downloadAuthed, tokens } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { useProject } from '@/lib/project'
import { PageHeader } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

const CSV_TABLES: [string, string][] = [
  ['signals', 'Сигнали'],
  ['kano', 'Кано'],
  ['decisions', 'Рішення'],
  ['codings', 'Кодування'],
  ['alternatives', 'Альтернативи'],
]

export function ReportPage() {
  const { id, project } = useProject()
  const rep = useApi(() => api.report(id), [id])
  const md = typeof rep.data === 'string' ? rep.data : rep.data ? JSON.stringify(rep.data, null, 2) : ''
  const url = api.reportUrl(id)
  const [err, setErr] = useState<string>()
  const [csvBusy, setCsvBusy] = useState<string>()
  async function exportCsv(t: string) {
    setCsvBusy(t)
    setErr(undefined)
    try {
      await downloadAuthed(api.exportUrl(id, t), `sonar-${t}.csv`)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setCsvBusy(undefined)
    }
  }

  async function download(e: MouseEvent) {
    e.preventDefault()
    setErr(undefined)
    try {
      const res = await fetch(url, { headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {} })
      if (!res.ok) throw new Error(`Помилка ${res.status}`)
      const blob = await res.blob()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `sonar-report-${(project?.name ?? id).toString().replace(/[^\p{L}\p{N}]+/gu, '-')}.md`
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    } catch (e2) {
      setErr((e2 as Error).message)
    }
  }

  return (
    <>
      <PageHeader
        title="Звіт"
        description="Звіт у Markdown: карта потреб, сигнали з рівнями доказовості, альтернативи, анкета другої хвилі і журнал рішень."
        method={<p>Твердження без ланцюжка «цитата → код → тема → сигнал» до звіту не потрапляє. Звіт фіксує версію методик, за якими його пораховано.</p>}
        actions={
          <>
            <Button variant="outline" onClick={() => rep.reload()} disabled={rep.loading}>
              <RotateCw aria-hidden /> Оновити
            </Button>
            <Button variant="outline" onClick={() => window.print()} disabled={!md.trim()}>
              <Printer aria-hidden /> Друк / PDF
            </Button>
            <Button asChild>
              <a href={url} onClick={download}>
                <Download aria-hidden /> report.md
              </a>
            </Button>
          </>
        }
      />
      <InlineError message={err} />
      <Card className="mb-6 print:hidden">
        <CardContent className="flex flex-col gap-3 p-5">
          <h2 className="font-semibold">Таблиці CSV</h2>
          <p className="text-sm text-muted-foreground">Відкриваються в Google Таблицях або Excel (Файл → Імпорт). Кодування UTF-8.</p>
          <div className="flex flex-wrap gap-2">
            {CSV_TABLES.map(([t, label]) => (
              <Button key={t} variant="outline" size="sm" onClick={() => exportCsv(t)} disabled={csvBusy === t}>
                <Table2 aria-hidden /> {csvBusy === t ? 'Готуємо…' : label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>
      <DataState loading={rep.loading} error={rep.error} empty={!md.trim()} onRetry={rep.reload} emptyHint="Звіт формується з результатів конвеєра — запустіть його на екрані «Огляд».">
        <Card className="print:border-0 print:shadow-none">
          <CardContent className="p-6 sm:p-10 print:p-0">
            <article className="prose-sonar" id="report-print">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  a: ({ href, children }) => (
                    <a href={href} target={href?.startsWith('http') ? '_blank' : undefined} rel="noopener noreferrer">
                      {children}
                    </a>
                  ),
                }}
              >
                {md}
              </ReactMarkdown>
            </article>
          </CardContent>
        </Card>
      </DataState>
    </>
  )
}
