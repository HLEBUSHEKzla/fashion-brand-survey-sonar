import { useContext, useEffect } from 'react'
import { ProjectContext } from './project'

/** Назва вкладки браузера: «Сигнали · Назва проєкту · Сонар». */
export function useTitle(label?: string) {
  const name = useContext(ProjectContext)?.project?.name
  useEffect(() => {
    document.title = [label, name, 'Сонар'].filter(Boolean).join(' · ')
  }, [label, name])
}
