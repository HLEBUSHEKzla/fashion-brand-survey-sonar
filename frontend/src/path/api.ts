import { downloadAuthed, request, tokens } from '@/lib/api'
import type { Loose } from '@/lib/utils'
import type { Answer, Hint, Meeting, Objection, OpenQuestion, Pack, PathMap, PathOverview, PrepareView, Sheet, StepView, Summary } from './types'

/** Усе, що потрібно екранам шляху. Адреси зібрано тут, щоб екрани про них не знали. */
export function pathApi(pid: string) {
  const p = `/api/projects/${pid}`
  const j = `${p}/journey`
  const send = <T,>(method: string, path: string, json: unknown = {}) => request<T>(`${p}${path}`, { method, json })
  const file = <T,>(path: string, f: File, fields: Record<string, string> = {}) => {
    const form = new FormData()
    form.append('file', f)
    for (const [k, v] of Object.entries(fields)) if (v !== '') form.append(k, v)
    return request<T>(`${p}${path}`, { method: 'POST', form })
  }
  return {
    get: <T = Loose>(path: string) => request<T>(`${p}${path}`),
    post: <T = Loose>(path: string, json?: unknown) => send<T>('POST', path, json),
    put: <T = Loose>(path: string, json?: unknown) => send<T>('PUT', path, json),
    patch: <T = Loose>(path: string, json?: unknown) => send<T>('PATCH', path, json),
    del: <T = Loose>(path: string) => request<T>(`${p}${path}`, { method: 'DELETE' }),
    file,
    download: (path: string, name: string) => downloadAuthed(`${p}${path}`, name),

    overview: () => request<PathOverview>(j),
    map: () => request<PathMap>(`${j}/map`),
    step: (n: number) => request<StepView>(`${j}/steps/${n}`),
    prepare: (n: number) => request<PrepareView>(`${j}/steps/${n}/prepare`),
    answer: (n: number, q: string, body: Partial<Pick<Answer, 'text' | 'value' | 'unknown'>>) => request<Answer>(`${j}/steps/${n}/answers/${q}`, { method: 'PUT', json: body }),
    sendAnswers: (n: number) => request(`${j}/steps/${n}/answers/send`, { method: 'POST' }),
    clarify: (n: number) => request<{ items: { question_id: string; ask: string }[] }>(`${j}/steps/${n}/clarify`, { method: 'POST' }),
    openAnswer: (q: string, opened: boolean) => request(`${j}/answers/${q}/open`, { method: 'POST', json: { opened } }),
    readHints: (n: number) => request<Hint[] | { hints: Hint[] }>(`${j}/steps/${n}/hints/check`, { method: 'POST' }),
    dismiss: (n: number, code: string, reason: string, meeting = false) => request(`${j}/steps/${n}/hints/${encodeURIComponent(code)}/dismiss`, { method: 'POST', json: { reason, meeting } }),
    seen: (n: number, code: string) => request(`${j}/steps/${n}/hints/${encodeURIComponent(code)}/seen`, { method: 'POST' }),
    meeting: (n: number) => request<Meeting | null>(`${j}/steps/${n}/meeting`),
    startMeeting: (n: number, topic = '', again = false) => request<Meeting>(`${j}/steps/${n}/meeting`, { method: 'POST', json: { topic, again } }),
    move: (n: number, position: number) => request<Meeting>(`${j}/steps/${n}/meeting/move`, { method: 'POST', json: { position } }),
    closeMeeting: (n: number) => request<Summary>(`${j}/steps/${n}/meeting/close`, { method: 'POST' }),
    summary: (n: number) => request<Summary>(`${j}/steps/${n}/summary`),
    opinion: (n: number, topic: string, text: string, option: string) => request(`${j}/steps/${n}/topics/${topic}/opinion`, { method: 'POST', json: { text, option } }),
    objections: (n: number, topic: string) => request<{ objections: Objection[] }>(`${j}/steps/${n}/topics/${topic}/objections`, { method: 'POST' }),
    decide: (n: number, topic: string, body: { outcome: string; statement?: string; option?: string; reason?: string; ground?: string }) =>
      request<Loose>(`${j}/steps/${n}/topics/${topic}/decide`, { method: 'POST', json: body }),
    keep: (id: number, reason: string) => request(`${j}/decisions/${id}/keep`, { method: 'POST', json: { reason } }),
    still: (id: number | string) => request(`${j}/decisions/${id}/still`, { method: 'POST' }),
    openQuestions: () => request<OpenQuestion[]>(`${j}/open-questions`),
    packs: () => request<Pack[]>(`${j}/packs`),
    savePacks: (ids: string[]) => request<Pack[]>(`${j}/packs`, { method: 'PUT', json: { ids } }),
    sheet: (key: string) => request<Sheet>(`${j}/sheets/${key}`),
    saveSheet: (key: string, data: Sheet['data']) => request<Sheet>(`${j}/sheets/${key}`, { method: 'PUT', json: { data } }),
  }
}

export type PathApi = ReturnType<typeof pathApi>

/** Картинки з дошки віддаються лише за входом, тому їх читаємо як файл, а не посиланням. */
export async function readImage(pid: string, id: number): Promise<string> {
  const r = await fetch(`/api/projects/${pid}/collection/images/${id}`, { headers: { Authorization: `Bearer ${tokens.access ?? ''}` } })
  if (!r.ok) throw new Error('Зображення не відкрилося')
  return URL.createObjectURL(await r.blob())
}
