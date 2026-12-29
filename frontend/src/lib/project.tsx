import { createContext, useContext } from 'react'
import type { Project } from './api'

export interface ProjectCtx {
  id: string
  project: Project | undefined
  reload: () => Promise<void>
  /** Режим дослідника: змінювати дані й запускати розбір може ведучий (analyst або owner). */
  canEdit: boolean
  /** Шлях: відповідати, вирішувати й заповнювати таблиці може і засновник. */
  canTake: boolean
}

export const ProjectContext = createContext<ProjectCtx | null>(null)

export function useProject(): ProjectCtx {
  const c = useContext(ProjectContext)
  if (!c) throw new Error('useProject поза ProjectLayout')
  return c
}
