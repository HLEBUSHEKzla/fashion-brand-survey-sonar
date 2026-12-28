import { useCallback, useEffect, useLayoutEffect, useState } from 'react'

export type Theme = 'light' | 'dark'

function current(): Theme {
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light'
}

/** Фон конкретного екрана поверх обраної теми: ink — вхід, cobalt — запитання й діалог. */
export function useGround(ground: 'ink' | 'cobalt') {
  useLayoutEffect(() => {
    const root = document.documentElement
    root.classList.add(ground)
    return () => root.classList.remove(ground)
  }, [ground])
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(current)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    try {
      localStorage.setItem('sonar.theme', theme)
    } catch {
      /* ignore */
    }
  }, [theme])
  const toggle = useCallback(() => setTheme((t) => (t === 'dark' ? 'light' : 'dark')), [])
  return { theme, toggle }
}
