import { useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import { useApi } from '@/lib/useApi'
import { list, num, pick, str, textOf, type Loose } from '@/lib/utils'
import { Section } from '@/components/page'
import { DataState, InlineError } from '@/components/states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'

type CodeLite = { id: string; name: string; family?: string }

/**
 * Золотий набір: людина кодує фрагменти наосліп (коди моделі не показуються),
 * після чого рахується каппа Коена «людина — модель» по кожному коду. Ціль — κ ≥ 0,6.
 */
export function GoldSet({ projectId, codes, canEdit }: { projectId: string; codes: CodeLite[]; canEdit: boolean }) {
  const g = useApi(() => api.gold(projectId), [projectId])
  const items = list<Loose>(g.data, 'items')
  const target = num(g.data, 'target') ?? items.length
  const done = num(g.data, 'done') ?? items.filter((x) => Array.isArray(pick(x, 'code_ids'))).length
  const goal = num(g.data, 'goal') ?? 0.6
  const meanKappa = num(g.data, 'mean_kappa')
  const perCode = pick<Loose>(g.data, 'per_code') ?? {}
  const [idx, setIdx] = useState(0)
  const placed = useRef(false)
  // Стартуємо з першого незакодованого лише раз: інакше після кожного збереження повертало б до пропущених.
  useEffect(() => {
    if (placed.current || !items.length) return
    placed.current = true
    const firstOpen = items.findIndex((x) => !Array.isArray(pick(x, 'code_ids')))
    setIdx(firstOpen >= 0 ? firstOpen : 0)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [g.data])
  const cur = items[idx]
  const byName = Object.fromEntries(codes.map((c) => [c.id, c.name]))

  return (
    <DataState loading={g.loading} error={g.error} empty={items.length === 0} onRetry={g.reload} emptyTitle="Золотого набору ще немає" emptyHint="Він формується після затвердження кодбука: випадкова вибірка фрагментів для ручного кодування.">
      <div className="mb-6 grid gap-4 md:grid-cols-3">
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">Закодовано людиною</p>
            <p className="text-2xl font-semibold tabular-nums">
              {done} / {target}
            </p>
            <Progress value={target ? (done / target) * 100 : 0} label="Прогрес золотого набору" className="mt-2" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">Середня каппа «людина — модель»</p>
            <p className="text-2xl font-semibold tabular-nums">{meanKappa !== undefined ? meanKappa.toFixed(2) : '—'}</p>
            <p className={`text-xs ${meanKappa !== undefined && meanKappa < goal ? 'text-destructive' : 'text-muted-foreground'}`}>
              ціль ≥ {goal.toFixed(1).replace('.', ',')}
              {meanKappa !== undefined && (meanKappa >= goal ? ' — досягнуто' : ' — не досягнуто: коди з низькою каппою варто уточнити')}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-sm text-muted-foreground">
            Кодуй наосліп: коди моделі тут не показуються. Каппа Коена рахується по кожному коду; на малому наборі вона нестабільна.
          </CardContent>
        </Card>
      </div>

      {cur && canEdit && (
        <GoldItem
          key={str(cur, 'fragment')}
          projectId={projectId}
          item={cur}
          codes={codes}
          index={idx}
          total={items.length}
          onPrev={() => setIdx((i) => Math.max(0, i - 1))}
          onNext={() => setIdx((i) => Math.min(items.length - 1, i + 1))}
          onSaved={() => g.reload()}
        />
      )}

      {Object.keys(perCode).length > 0 && (
        <Section title="Каппа за кодами" id="gold-kappa-h">
          <Table caption="Узгодженість людини і моделі за кодами">
            <THead>
              <TR>
                <TH>Код</TH>
                <TH className="text-right">κ</TH>
                <TH>Оцінка</TH>
                <TH className="text-right">Людина</TH>
                <TH className="text-right">Модель</TH>
              </TR>
            </THead>
            <TBody>
              {Object.entries(perCode).map(([cid, v]) => {
                const k = num(v, 'kappa')
                return (
                  <TR key={cid}>
                    <TD>
                      {byName[cid] ?? cid} <span className="font-mono text-xs text-muted-foreground">{cid}</span>
                    </TD>
                    <TD className={`text-right tabular-nums ${k !== undefined && k < goal ? 'text-destructive' : ''}`}>{k !== undefined ? k.toFixed(2) : <span className="text-xs text-muted-foreground">замало прикладів</span>}</TD>
                    <TD className="text-muted-foreground">{str(v, 'band') ?? '—'}</TD>
                    <TD className="text-right tabular-nums">{num(v, 'human') ?? '—'}</TD>
                    <TD className="text-right tabular-nums">{num(v, 'model') ?? '—'}</TD>
                  </TR>
                )
              })}
            </TBody>
          </Table>
        </Section>
      )}
    </DataState>
  )
}

function GoldItem({ projectId, item, codes, index, total, onPrev, onNext, onSaved }: { projectId: string; item: Loose; codes: CodeLite[]; index: number; total: number; onPrev: () => void; onNext: () => void; onSaved: () => void }) {
  const existing = pick(item, 'code_ids')
  const [sel, setSel] = useState<string[]>(Array.isArray(existing) ? existing.map(textOf) : [])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()
  const fragment = str(item, 'fragment') ?? ''
  async function save() {
    setPending(true)
    setError(undefined)
    try {
      await api.putGold(projectId, fragment, sel)
      onSaved()
      onNext()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  const families = Array.from(new Set(codes.map((c) => c.family ?? 'Інші')))
  return (
    <Card className="mb-8">
      <CardContent className="flex flex-col gap-4 p-5">
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span>
            Фрагмент {index + 1} з {total}
          </span>
          <span className="font-mono text-xs">[{fragment}]</span>
          <span>респондент {str(item, 'respondent')}</span>
          {Array.isArray(existing) && (
            <Badge variant="outline">
              закодовано
            </Badge>
          )}
        </div>
        {str(item, 'context') && <p className="text-sm italic text-muted-foreground">Питання: {str(item, 'context')}</p>}
        <blockquote className="border-l-2 border-primary pl-4 font-serif text-lg leading-relaxed">{str(item, 'text')}</blockquote>
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Які коди тут є? (можна кілька або жодного)</legend>
          <div className="flex flex-col gap-3">
            {families.map((fam) => (
              <div key={fam}>
                <p className="mb-1 label-caps text-muted-foreground">{fam}</p>
                <div className="flex flex-wrap gap-2">
                  {codes
                    .filter((c) => (c.family ?? 'Інші') === fam)
                    .map((c) => {
                      const on = sel.includes(c.id)
                      return (
                        <label key={c.id} className={`flex cursor-pointer items-center gap-1.5 rounded-md border px-2.5 py-1 text-sm ${on ? 'border-foreground bg-foreground text-background' : 'border-border hover:bg-muted'}`}>
                          <input type="checkbox" className="size-4 accent-[var(--primary)]" checked={on} onChange={(e) => setSel((s) => (e.target.checked ? [...s, c.id] : s.filter((x) => x !== c.id)))} />
                          {c.name}
                        </label>
                      )
                    })}
                </div>
              </div>
            ))}
          </div>
        </fieldset>
        <InlineError message={error} />
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={onPrev} disabled={index === 0}>
            Попередній
          </Button>
          <Button onClick={save} disabled={pending}>
            {pending ? 'Зберігаємо…' : sel.length ? `Зберегти (${sel.length}) і далі` : 'Кодів немає — зберегти і далі'}
          </Button>
          <Button variant="ghost" onClick={onNext} disabled={index >= total - 1}>
            Пропустити
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
