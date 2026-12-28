import { createContext, useContext } from 'react'
import type { Project } from './api'

export interface ProjectCtx {
  id: string
  project: Project | undefined
  reload: () => Promise<void>
  /** Чи може поточна роль змінювати дані (analyst або owner). */
  canEdit: boolean
}

export const ProjectContext = createContext<ProjectCtx | null>(null)

export function useProject(): ProjectCtx {
  const c = useContext(ProjectContext)
  if (!c) throw new Error('useProject поза ProjectLayout')
  return c
}
