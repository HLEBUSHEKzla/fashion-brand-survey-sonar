import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from './api'

export interface ApiState<T> {
  data: T | undefined
  error: ApiError | Error | undefined
  loading: boolean
  reload: () => Promise<void>
  setData: (v: T | undefined) => void
}

/** Завантаження даних з API з повторним запитом за потреби. Помилки не «валять» сторінку. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[], opts: { enabled?: boolean } = {}): ApiState<T> {
  const enabled = opts.enabled ?? true
  const [data, setData] = useState<T | undefined>(undefined)
  const [error, setError] = useState<ApiError | Error | undefined>(undefined)
  const [loading, setLoading] = useState<boolean>(enabled)
  const fnRef = useRef(fn)
  fnRef.current = fn
  const seq = useRef(0)

  const reload = useCallback(async () => {
    const my = ++seq.current
    setLoading(true)
    try {
      const v = await fnRef.current()
      if (my === seq.current) {
        setData(v)
        setError(undefined)
      }
    } catch (e) {
      if (my === seq.current) setError(e as Error)
    } finally {
      if (my === seq.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (enabled) void reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, ...deps])

  return { data, error, loading, reload, setData }
}

/** Виконання дії (POST/PUT) зі станом «виконується» і помилкою. */
export function useAction<A extends unknown[], R>(fn: (...args: A) => Promise<R>) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | undefined>()
  const run = useCallback(
    async (...args: A): Promise<R | undefined> => {
      setPending(true)
      setError(undefined)
      try {
        return await fn(...args)
      } catch (e) {
        setError((e as Error).message || 'Невідома помилка')
        return undefined
      } finally {
        setPending(false)
      }
    },
    [fn],
  )
  return { run, pending, error, setError }
}
