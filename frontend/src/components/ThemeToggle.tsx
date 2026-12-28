import { Moon, Sun } from 'lucide-react'
import { Button } from './ui/button'
import { useTheme } from '@/lib/theme'

export function ThemeToggle() {
  const { theme, toggle } = useTheme()
  const dark = theme === 'dark'
  return (
    <Button variant="ghost" size="icon" className="theme-toggle" onClick={toggle} aria-label={dark ? 'Увімкнути світлу тему' : 'Увімкнути темну тему'} title={dark ? 'Світла тема' : 'Темна тема'}>
      {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </Button>
  )
}
