import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, RotateCw } from 'lucide-react'
import { Button } from './ui/button'

const RELOAD_KEY = 'sonar.chunk-reload-at'

/** Помилка завантаження частини застосунку після нової збірки (старий chunk зник). */
export function isChunkError(e: unknown): boolean {
  const msg = String((e as Error)?.message ?? e ?? '')
  return /dynamically imported module|Importing a module script failed|Failed to fetch dynamically|error loading dynamically|ChunkLoadError|preload/i.test(msg)
}

/** Одне автоматичне перезавантаження на хвилину — захист від нескінченного циклу. */
export function reloadOnceForNewBuild(): boolean {
  try {
    const last = Number(sessionStorage.getItem(RELOAD_KEY) ?? 0)
    if (Date.now() - last < 60_000) return false
    sessionStorage.setItem(RELOAD_KEY, String(Date.now()))
  } catch {
    /* sessionStorage недоступний — все одно пробуємо один раз */
  }
  window.location.reload()
  return true
}

export function installChunkReload() {
  window.addEventListener('vite:preloadError', (event) => {
    if (reloadOnceForNewBuild()) event.preventDefault()
  })
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<{ children: ReactNode; scope?: 'app' | 'route' }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Помилка інтерфейсу', error, info.componentStack)
    if (isChunkError(error)) reloadOnceForNewBuild()
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    const chunk = isChunkError(error)
    return (
      <div role="alert" className={this.props.scope === 'route' ? 'py-16' : 'flex min-h-screen items-center justify-center px-6'}>
        <div className="mx-auto max-w-lg text-center">
          <AlertTriangle className="mx-auto size-8 text-[var(--ev-signal-fg)]" aria-hidden />
          <h1 className="mt-4 font-serif text-2xl font-semibold">{chunk ? 'Вийшла нова версія Сонара' : 'Щось пішло не так на цьому екрані'}</h1>
          <p className="mt-2 text-muted-foreground">
            {chunk
              ? 'Сторінку відкрито до оновлення, і частина файлів уже змінилася. Оновіть сторінку — дані не втратяться.'
              : 'Дані на сервері не постраждали. Спробуйте оновити сторінку; якщо помилка повториться, повідомте розробника.'}
          </p>
          {!chunk && <p className="mt-3 break-words font-mono text-xs text-muted-foreground">{error.message}</p>}
          <div className="mt-6 flex justify-center gap-2">
            <Button onClick={() => window.location.reload()}>
              <RotateCw aria-hidden /> Оновити
            </Button>
            {this.props.scope === 'route' && (
              <Button variant="outline" onClick={() => this.setState({ error: null })}>
                Спробувати ще раз
              </Button>
            )}
          </div>
        </div>
      </div>
    )
  }
}
