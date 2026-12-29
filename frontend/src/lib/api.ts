/**
 * Невеликий клієнт API Сонара.
 * Токени зберігаються в localStorage; на 401 клієнт один раз пробує /api/auth/refresh
 * і повторює запит. Якщо оновити не вдалося — сесія завершується (подія sonar:logout).
 */
import type { Loose } from './utils'

const ACCESS_KEY = 'sonar.access'
const REFRESH_KEY = 'sonar.refresh'
export const LOGOUT_EVENT = 'sonar:logout'

export interface Tokens {
  access_token: string
  refresh_token?: string
  token_type?: string
}

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(t: Tokens) {
    localStorage.setItem(ACCESS_KEY, t.access_token)
    if (t.refresh_token) localStorage.setItem(REFRESH_KEY, t.refresh_token)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

export class ApiError extends Error {
  status: number
  body: unknown
  constructor(status: number, message: string, body?: unknown) {
    super(message)
    this.status = status
    this.body = body
  }
}

function messageFrom(status: number, body: unknown): string {
  if (body && typeof body === 'object') {
    const detail = (body as Loose).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((d) => (d && typeof d === 'object' ? `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}` : String(d)))
        .join('; ')
    }
    if (typeof (body as Loose).message === 'string') return (body as Loose).message
  }
  if (typeof body === 'string' && body.trim()) return body.slice(0, 300)
  if (status === 0) return 'Немає з’єднання з сервером'
  if (status === 401) return 'Потрібно увійти знову'
  if (status === 403) return 'Недостатньо прав для цієї дії'
  if (status === 404) return 'Не знайдено (можливо, етап ще не виконано)'
  if (status === 409) return 'Конфлікт стану: дія зараз недоступна'
  if (status === 429) return 'Перевищено ліміт запитів або бюджет моделі'
  if (status >= 500) return 'Помилка сервера'
  return `Помилка ${status}`
}

async function parse(res: Response): Promise<unknown> {
  const type = res.headers.get('content-type') ?? ''
  if (res.status === 204) return null
  if (type.includes('application/json')) {
    try {
      return await res.json()
    } catch {
      return null
    }
  }
  return await res.text()
}

let refreshing: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  const rt = tokens.refresh
  if (!rt) return false
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const res = await fetch('/api/auth/refresh', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: rt }),
        })
        if (!res.ok) return false
        const t = (await res.json()) as Tokens
        if (!t?.access_token) return false
        tokens.set(t)
        return true
      } catch {
        return false
      } finally {
        setTimeout(() => (refreshing = null), 0)
      }
    })()
  }
  return refreshing
}

export interface RequestOptions {
  method?: string
  json?: unknown
  form?: FormData | URLSearchParams
  query?: Record<string, string | number | undefined | null>
  auth?: boolean
  signal?: AbortSignal
}

export async function request<T = unknown>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = 'GET', json, form, query, auth = true, signal } = opts
  let url = path
  if (query) {
    const qs = new URLSearchParams()
    for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    const s = qs.toString()
    if (s) url += (url.includes('?') ? '&' : '?') + s
  }

  const doFetch = () => {
    const headers: Record<string, string> = { Accept: 'application/json' }
    if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`
    let body: BodyInit | undefined
    if (json !== undefined) {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(json)
    } else if (form) {
      body = form
    }
    return fetch(url, { method, headers, body, signal })
  }

  let res: Response
  try {
    res = await doFetch()
  } catch (e) {
    if ((e as Error)?.name === 'AbortError') throw e
    throw new ApiError(0, messageFrom(0, null))
  }

  if (res.status === 401 && auth) {
    if (await tryRefresh()) {
      res = await doFetch()
    }
    if (res.status === 401) {
      tokens.clear()
      window.dispatchEvent(new Event(LOGOUT_EVENT))
    }
  }

  const body = await parse(res)
  if (!res.ok) throw new ApiError(res.status, messageFrom(res.status, body), body)
  return body as T
}

/* ---------- Типи (толерантні: бекенд може віддавати більше або менше полів) ---------- */

export type Role = 'viewer' | 'analyst' | 'owner' | string

export interface User {
  id: number | string
  email: string
  name?: string
}

export interface Project {
  id: number | string
  name: string
  description?: string
  category?: string
  role?: Role
  brand_dna?: unknown
  research_goals?: unknown
  created_at?: string
  [k: string]: unknown
}

export interface Budget {
  mode?: 'fake' | 'live' | string
  spent_usd?: number
  limit_usd?: number
  run_limit_usd?: number
  share?: number
  alert?: boolean
  by_task?: { task: string; calls?: number; cost_usd?: number }[]
}

export interface DecisionIn {
  gate: string
  choice: string
  reason: string
  own_opinion?: string
}

export type Id = number | string
const p = (id: Id) => `/api/projects/${encodeURIComponent(String(id))}`

/* ---------- Ендпоінти ---------- */

export const api = {
  login: async (email: string, password: string) => {
    const form = new URLSearchParams()
    form.set('username', email)
    form.set('password', password)
    const t = await request<Tokens>('/api/auth/login', { method: 'POST', form, auth: false })
    tokens.set(t)
    return t
  },
  me: () => request<User>('/api/auth/me'),
  health: () => request<Loose>('/health', { auth: false }),

  projects: () => request<unknown>('/api/projects'),
  createProject: (name: string, description: string, category = '') =>
    request<Project>('/api/projects', { method: 'POST', json: { name, description, category } }),
  project: (id: Id) => request<Project>(p(id)),
  updateBrand: (id: Id, brand_dna: unknown, research_goals: unknown) =>
    request(`${p(id)}/brand`, { method: 'PUT', json: { brand_dna, research_goals } }),
  loadDemo: (id: Id) => request<Loose>(`${p(id)}/demo`, { method: 'POST' }),

  pipeline: (id: Id) => request<Loose>(`${p(id)}/pipeline`),
  runPipeline: (id: Id) => request<Loose>(`${p(id)}/pipeline/run`, { method: 'POST' }),
  resetPipeline: (id: Id, stage: string) => request<Loose>(`${p(id)}/pipeline/reset`, { method: 'POST', json: { stage } }),
  decide: (id: Id, d: DecisionIn) => request<Loose>(`${p(id)}/decisions`, { method: 'POST', json: d }),
  decisions: (id: Id) => request<unknown>(`${p(id)}/decisions`),

  plan: (id: Id) => request<Loose>(`${p(id)}/plan`),
  savePlan: (id: Id, plan: unknown) => request<Loose>(`${p(id)}/plan`, { method: 'PUT', json: plan }),
  audit: (id: Id) => request<Loose>(`${p(id)}/plan/audit`),
  submitCvi: (id: Id, expert: string, ratings: Record<string, number>) =>
    request<Loose>(`${p(id)}/plan/cvi`, { method: 'POST', json: { expert, ratings } }),

  uploadFile: (id: Id, file: File, extra?: Record<string, string>) => {
    const form = new FormData()
    form.append('file', file)
    for (const [k, v] of Object.entries(extra ?? {})) if (v) form.append(k, v)
    return request<Loose>(`${p(id)}/files`, { method: 'POST', form })
  },
  importSheet: (id: Id, url: string) => request<Loose>(`${p(id)}/sheets`, { method: 'POST', json: { url } }),
  respondents: (id: Id) => request<unknown>(`${p(id)}/respondents`),
  patchRespondent: (id: Id, rid: Id, patch: { transcript_verified?: boolean; speaker_roles?: Record<string, string> }) =>
    request<Loose>(`${p(id)}/respondents/${encodeURIComponent(String(rid))}`, { method: 'PATCH', json: patch }),
  fragments: (id: Id, q: { q?: string; source_type?: string; respondent?: string }) =>
    request<unknown>(`${p(id)}/fragments`, { query: q }),

  codebook: (id: Id) => request<Loose>(`${p(id)}/codebook`),
  updateCode: (id: Id, codeId: Id, code: unknown) =>
    request<Loose>(`${p(id)}/codebook/codes/${encodeURIComponent(String(codeId))}`, { method: 'PUT', json: code }),
  codings: (id: Id) => request<unknown>(`${p(id)}/codings`),

  themes: (id: Id) => request<unknown>(`${p(id)}/themes`),
  saturation: (id: Id) => request<Loose>(`${p(id)}/saturation`),
  signals: (id: Id) => request<unknown>(`${p(id)}/signals`),

  alternatives: (id: Id) => request<unknown>(`${p(id)}/alternatives`),
  wave2: (id: Id) => request<Loose>(`${p(id)}/wave2`),
  wave2DemoResults: (id: Id) => request<Loose>(`${p(id)}/wave2/demo-results`, { method: 'POST' }),
  wave2Results: (id: Id, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Loose>(`${p(id)}/wave2/results`, { method: 'POST', form })
  },

  chatHistory: (id: Id) => request<unknown>(`${p(id)}/chat`),
  ask: (id: Id, question: string) => request<Loose>(`${p(id)}/chat`, { method: 'POST', json: { question } }),

  knowledge: (id: Id) => request<unknown>(`${p(id)}/knowledge`),
  addKnowledge: (id: Id, title: string, text: string, kind?: string) =>
    request<Loose>(`${p(id)}/knowledge`, { method: 'POST', json: { title, text, kind } }),
  checkKnowledge: (id: Id, docId: Id) =>
    request<Loose>(`${p(id)}/knowledge/${encodeURIComponent(String(docId))}/check`, { method: 'POST' }),

  ideas: (id: Id) => request<unknown>(`${p(id)}/ideas`),
  addIdea: (id: Id, title: string, description: string) =>
    request<Loose>(`${p(id)}/ideas`, { method: 'POST', json: { title, description } }),
  assessIdea: (id: Id, ideaId: Id) =>
    request<Loose>(`${p(id)}/ideas/${encodeURIComponent(String(ideaId))}/assess`, { method: 'POST' }),

  competitors: (id: Id) => request<unknown>(`${p(id)}/competitors`),
  addCompetitor: (id: Id, c: { name: string; tier: string; url?: string; notes?: string }) =>
    request<Loose>(`${p(id)}/competitors`, { method: 'POST', json: c }),
  analyzeCompetitor: (id: Id, cid: Id) =>
    request<Loose>(`${p(id)}/competitors/${encodeURIComponent(String(cid))}/analyze`, { method: 'POST' }),

  research: (id: Id) => request<unknown>(`${p(id)}/research`),
  search: (id: Id, query: string) => request<Loose>(`${p(id)}/research`, { method: 'POST', json: { query } }),

  reportUrl: (id: Id) => `${p(id)}/report.md`,
  report: (id: Id) => request<string>(`${p(id)}/report.md`),

  // --- Розширення за docs/FIX_PLAN.md ---
  methods: () => request<Loose>('/api/methods'),
  changePassword: (old_password: string, new_password: string) =>
    request<Loose>('/api/auth/password', { method: 'POST', json: { old_password, new_password } }),
  patchProject: (id: Id, patch: { name?: string; description?: string; category?: string }) => request<Project>(p(id), { method: 'PATCH', json: patch }),
  deleteProject: (id: Id, confirm: string) => request<Loose>(p(id), { method: 'DELETE', query: { confirm } }),
  members: (id: Id) => request<unknown>(`${p(id)}/members`),
  addMember: (id: Id, m: { email: string; name?: string; role: string; password?: string }) => request<Loose>(`${p(id)}/members`, { method: 'POST', json: m }),
  patchMember: (id: Id, uid: Id, role: string) => request<Loose>(`${p(id)}/members/${uid}`, { method: 'PATCH', json: { role } }),
  deleteMember: (id: Id, uid: Id) => request<Loose>(`${p(id)}/members/${uid}`, { method: 'DELETE' }),

  runAudit: (id: Id) => request<Loose>(`${p(id)}/plan/audit/run`, { method: 'POST' }),
  patchFinding: (id: Id, fid: Id, body: { status: string; reason?: string; new_text?: string }) =>
    request<Loose>(`${p(id)}/plan/audit/${fid}`, { method: 'PATCH', json: body }),
  planVersions: (id: Id) => request<unknown>(`${p(id)}/plan/versions`),
  planVersion: (id: Id, v: Id) => request<Loose>(`${p(id)}/plan/versions/${v}`),
  restorePlanVersion: (id: Id, v: Id) => request<Loose>(`${p(id)}/plan/versions/${v}/restore`, { method: 'POST' }),

  patchFragment: (id: Id, fid: Id, body: { text?: string; speaker_role?: string }) =>
    request<Loose>(`${p(id)}/fragments/${encodeURIComponent(String(fid))}`, { method: 'PATCH', json: body }),
  closedAnswers: (id: Id) => request<Loose>(`${p(id)}/closed-answers`),
  contrasts: (id: Id, by?: string) => request<Loose>(`${p(id)}/closed-answers/contrasts${by ? `?by=${encodeURIComponent(by)}` : ''}`),
  dataQuality: (id: Id) => request<Loose>(`${p(id)}/data-quality`),
  planTest: (id: Id, body: Loose) => request<Loose>(`${p(id)}/behavior-tests`, { method: 'POST', json: body }),
  testResult: (id: Id, tid: Id, body: { seen: number; did: number; note: string }) => request<Loose>(`${p(id)}/behavior-tests/${tid}/result`, { method: 'PUT', json: body }),
  signalKind: (id: Id, sid: Id, kind: string) => request<Loose>(`${p(id)}/signals/${sid}/kind`, { method: 'PUT', json: { kind } }),
  deleteRespondent: (id: Id, rid: Id) => request<Loose>(`${p(id)}/respondents/${rid}`, { method: 'DELETE' }),

  addCode: (id: Id, code: { name: string; definition: string; include: string; exclude: string; example: string }) =>
    request<Loose>(`${p(id)}/codebook/codes`, { method: 'POST', json: code }),
  deleteCode: (id: Id, codeId: Id) => request<Loose>(`${p(id)}/codebook/codes/${encodeURIComponent(String(codeId))}`, { method: 'DELETE' }),
  addCoding: (id: Id, c: { fragment: string; code_id: string; quote: string; stance: string }) => request<Loose>(`${p(id)}/codings`, { method: 'POST', json: c }),
  reviewCoding: (id: Id, cid: Id, review: string) => request<Loose>(`${p(id)}/codings/${cid}`, { method: 'PATCH', json: { review } }),
  gold: (id: Id) => request<Loose>(`${p(id)}/gold`),
  putGold: (id: Id, fragment: string, code_ids: string[]) =>
    request<Loose>(`${p(id)}/gold/${encodeURIComponent(fragment)}`, { method: 'PUT', json: { code_ids } }),

  insights: (id: Id) => request<Loose>(`${p(id)}/insights`),
  reviewSignal: (id: Id, sid: Id, body: { status: string; note: string; title?: string; claim?: string }) =>
    request<Loose>(`${p(id)}/signals/${encodeURIComponent(String(sid))}/review`, { method: 'PATCH', json: body }),

  putBusiness: (id: Id, key: string, body: Record<string, number>) => request<Loose>(`${p(id)}/alternatives/${key}/business`, { method: 'PUT', json: body }),
  putQuestionnaire: (id: Id, q: unknown) => request<Loose>(`${p(id)}/wave2/questionnaire`, { method: 'PUT', json: q }),
  putTarget: (id: Id, target: Record<string, number>) => request<Loose>(`${p(id)}/wave2/target`, { method: 'PUT', json: { target } }),
  runPilot: (id: Id) => request<Loose>(`${p(id)}/wave2/pilot`, { method: 'POST' }),
  questionnaireMdUrl: (id: Id) => `${p(id)}/wave2/questionnaire.md`,

  patchIdea: (id: Id, iid: Id, patch: Loose) => request<Loose>(`${p(id)}/ideas/${iid}`, { method: 'PATCH', json: patch }),
  deleteIdea: (id: Id, iid: Id) => request<Loose>(`${p(id)}/ideas/${iid}`, { method: 'DELETE' }),
  patchCompetitor: (id: Id, cid: Id, patch: Loose) => request<Loose>(`${p(id)}/competitors/${cid}`, { method: 'PATCH', json: patch }),
  deleteCompetitor: (id: Id, cid: Id) => request<Loose>(`${p(id)}/competitors/${cid}`, { method: 'DELETE' }),
  analyzeCompetitorWeb: (id: Id, cid: Id) => request<Loose>(`${p(id)}/competitors/${cid}/analyze`, { method: 'POST', query: { web: 'true' } }),
  competitorMap: (id: Id) => request<Loose>(`${p(id)}/competitors/map`),
  uploadKnowledge: (id: Id, file: File, kind?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (kind) form.append('kind', kind)
    return request<Loose>(`${p(id)}/knowledge/files`, { method: 'POST', form })
  },
  deleteKnowledge: (id: Id, did: Id) => request<Loose>(`${p(id)}/knowledge/${did}`, { method: 'DELETE' }),

  decisionOutcome: (id: Id, did: Id, outcome: string) => request<Loose>(`${p(id)}/decisions/${did}/outcome`, { method: 'PATCH', json: { outcome } }),
  estimate: (id: Id) => request<Loose>(`${p(id)}/pipeline/estimate`),
  exportUrl: (id: Id, table: string) => `${p(id)}/export/${table}.csv`,

  budget: () => request<Budget>('/api/llm/budget'),
  llmCalls: () => request<unknown>('/api/llm/calls'),
}

/** Завантажує файл з авторизацією (для .md, .csv тощо) і зберігає його на диск. */
export async function downloadAuthed(url: string, filename: string) {
  const doFetch = () => fetch(url, { headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {} })
  let res = await doFetch()
  if (res.status === 401 && (await tryRefresh())) res = await doFetch()
  if (!res.ok) throw new ApiError(res.status, messageFrom(res.status, await parse(res)))
  const blob = await res.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
