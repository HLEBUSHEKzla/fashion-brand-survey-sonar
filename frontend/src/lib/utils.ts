import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/** Безпечний доступ до полів відповіді бекенду: перше визначене значення з переліку ключів. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Loose = Record<string, any>

export function pick<T = unknown>(obj: unknown, ...keys: string[]): T | undefined {
  if (!obj || typeof obj !== 'object') return undefined
  const o = obj as Loose
  for (const k of keys) {
    const v = o[k]
    if (v !== undefined && v !== null) return v as T
  }
  return undefined
}

export function str(obj: unknown, ...keys: string[]): string | undefined {
  const v = pick(obj, ...keys)
  if (v === undefined) return undefined
  if (typeof v === 'string') return v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  return undefined
}

export function num(obj: unknown, ...keys: string[]): number | undefined {
  const v = pick(obj, ...keys)
  if (typeof v === 'number' && Number.isFinite(v)) return v
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v)
  return undefined
}

export function arr<T = Loose>(obj: unknown, ...keys: string[]): T[] {
  if (Array.isArray(obj) && keys.length === 0) return obj as T[]
  const v = keys.length ? pick(obj, ...keys) : obj
  return Array.isArray(v) ? (v as T[]) : []
}

/** Список з відповіді: або сам масив, або масив під одним із ключів. */
export function list<T = Loose>(data: unknown, ...keys: string[]): T[] {
  if (Array.isArray(data)) return data as T[]
  for (const k of [...keys, 'items', 'results', 'data']) {
    const v = pick(data, k)
    if (Array.isArray(v)) return v as T[]
  }
  return []
}

export function textOf(v: unknown): string {
  if (v === undefined || v === null) return ''
  if (typeof v === 'string') return v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  if (Array.isArray(v)) return v.map(textOf).filter(Boolean).join('; ')
  if (typeof v === 'object') {
    const s = str(v, 'text', 'title', 'name', 'label', 'quote', 'description')
    if (s) return s
    try {
      return JSON.stringify(v)
    } catch {
      return ''
    }
  }
  return ''
}

const dateFmt = new Intl.DateTimeFormat('uk-UA', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDate(v: unknown): string {
  if (!v) return '—'
  // SQLite віддає час без поясу, а він завжди в UTC
  const s = String(v)
  const d = new Date(/T[\d:.]+$/.test(s) ? `${s}Z` : s)
  if (Number.isNaN(d.getTime())) return String(v)
  return dateFmt.format(d)
}

/** Форма слова за числом: plural(21, 'людина', 'людини', 'людей') → «людина». */
export function plural(n: number, one: string, few: string, many: string): string {
  const d = n % 10
  const h = n % 100
  if (d === 1 && h !== 11) return one
  return d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many
}

export function formatUsd(v: number | undefined): string {
  if (v === undefined) return '—'
  return `$${v.toFixed(v < 1 ? 3 : 2)}`
}

export function pct(v: number | undefined, digits = 0): string {
  if (v === undefined) return '—'
  const x = v <= 1 ? v * 100 : v
  return `${x.toFixed(digits)}%`
}

/** Заголовки H1 і H2 набираються з малої літери; абревіатури, латиниця і власні назви лишаються. */
export function lowerFirst(s: string): string {
  return /^[А-ЯІЇЄҐ][а-яіїєґ’\s]/.test(s) && !/^(Кано|Сонар)/.test(s) ? s[0].toLowerCase() + s.slice(1) : s
}
