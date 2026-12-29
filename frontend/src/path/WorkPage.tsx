import { Link, useParams } from 'react-router-dom'
import { useProject } from '@/lib/project'
import { useTitle } from '@/lib/title'
import { useApi } from '@/lib/useApi'
import { pathApi } from './api'
import { Hints } from './bits'
import { Block, hasBlock } from './blocks'
import { SHARED_SHEETS, WORK_TITLES } from './links'
import { SheetEditor } from './SheetEditor'

/** Робочий екран: одна справа кроку. Вказівки, що стосуються саме її, стоять згори. */
export function WorkPage() {
  const { id } = useProject()
  const { n = '', block = '' } = useParams()
  const step = Number(n)
  const q = useApi(() => pathApi(id).step(step), [id, step])
  const sheet = block.startsWith('sheet:') ? block.slice(6) : ''
  const title = sheet ? (q.data?.sheets.find((s) => s.id === sheet)?.title ?? SHARED_SHEETS[sheet] ?? 'Таблиця') : WORK_TITLES[block]
  useTitle(title)
  const mine = (q.data?.hints ?? []).filter((h) => h.to === `work:${block}` || h.to === block)
  const known = sheet || hasBlock(block)
  return (
    <div className="flex max-w-4xl flex-col gap-10">
      <header className="flex flex-col gap-3">
        <Link to={`/projects/${id}/steps/${step}`} className="w-fit underline underline-offset-4">
          ← {q.data ? `Крок ${step}. ${q.data.title}` : `Крок ${step}`}
        </Link>
        <h1 className="display-1">{(title ?? 'такого екрана немає').toLowerCase()}</h1>
      </header>
      <Hints hints={mine} step={step} here />
      {known && (sheet ? <SheetEditor key={sheet} sheetKey={sheet} heading={false} onSaved={q.reload} /> : <Block key={block} name={block} step={step} />)}
    </div>
  )
}
