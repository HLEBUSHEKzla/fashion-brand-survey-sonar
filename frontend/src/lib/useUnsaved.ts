import { useEffect } from 'react'

/**
 * Застерігає від втрати незбережених правок: закриття вкладки браузера і перехід за посиланням усередині застосунку.
 * Кнопку «Назад» браузера не перехоплює: BrowserRouter цього не підтримує.
 */
export function useUnsaved(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return
    const onUnload = (e: BeforeUnloadEvent) => e.preventDefault()
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
      const a = (e.target as Element | null)?.closest?.('a[href]') as HTMLAnchorElement | null
      if (!a || a.target === '_blank' || a.origin !== location.origin || a.pathname === location.pathname) return
      if (!window.confirm('Є незбережені зміни. Піти без збереження?')) {
        e.preventDefault()
        e.stopPropagation()
      }
    }
    window.addEventListener('beforeunload', onUnload)
    document.addEventListener('click', onClick, true)
    return () => {
      window.removeEventListener('beforeunload', onUnload)
      document.removeEventListener('click', onClick, true)
    }
  }, [dirty])
}
