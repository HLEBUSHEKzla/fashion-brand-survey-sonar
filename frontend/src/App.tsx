import { lazy, Suspense } from 'react'
import type React from 'react'
import { ErrorBoundary, isChunkError, reloadOnceForNewBuild } from '@/components/ErrorBoundary'
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from '@/lib/auth'
import { Spinner } from '@/components/states'
import { LoginPage } from '@/modules/identity/LoginPage'
import { ProjectLayout } from '@/components/layout/ProjectLayout'

/** Ліниве завантаження сторінки: якщо chunk зник після нової збірки — одне перезавантаження. */
function page<T extends Record<string, unknown>>(load: () => Promise<T>, name: keyof T) {
  return lazy(() =>
    load()
      .then((m) => ({ default: m[name] as React.ComponentType }))
      .catch((e) => {
        if (isChunkError(e)) reloadOnceForNewBuild()
        throw e
      }),
  )
}

const ProjectsPage = page(() => import('@/modules/projects/ProjectsPage'), 'ProjectsPage')
const OverviewPage = page(() => import('@/modules/pipeline/OverviewPage'), 'OverviewPage')
const PlanAuditPage = page(() => import('@/modules/planning/PlanAuditPage'), 'PlanAuditPage')
const DataPage = page(() => import('@/modules/ingestion/DataPage'), 'DataPage')
const CodebookPage = page(() => import('@/modules/coding/CodebookPage'), 'CodebookPage')
const SignalsPage = page(() => import('@/modules/analysis/SignalsPage'), 'SignalsPage')
const AlternativesPage = page(() => import('@/modules/synthesis/AlternativesPage'), 'AlternativesPage')
const Wave2Page = page(() => import('@/modules/wave2/Wave2Page'), 'Wave2Page')
const ChatPage = page(() => import('@/modules/chat/ChatPage'), 'ChatPage')
const KnowledgePage = page(() => import('@/modules/knowledge/KnowledgePage'), 'KnowledgePage')
const IdeasPage = page(() => import('@/modules/ideas/IdeasPage'), 'IdeasPage')
const CompetitorsPage = page(() => import('@/modules/competitors/CompetitorsPage'), 'CompetitorsPage')
const ResearchPage = page(() => import('@/modules/research/ResearchPage'), 'ResearchPage')
const DecisionsPage = page(() => import('@/modules/decisions/DecisionsPage'), 'DecisionsPage')
const ReportPage = page(() => import('@/modules/reports/ReportPage'), 'ReportPage')
const InsightsPage = page(() => import('@/modules/insights/InsightsPage'), 'InsightsPage')
const MethodsPage = page(() => import('@/modules/methods/MethodsPage'), 'MethodsPage')
const SettingsPage = page(() => import('@/modules/settings/SettingsPage'), 'SettingsPage')

function RequireAuth() {
  const { user, ready } = useAuth()
  const loc = useLocation()
  if (!ready) return <Spinner className="justify-center py-24" label="Перевіряємо сесію…" />
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />
  return <Outlet />
}

function NotFound() {
  return (
    <main id="main" className="mx-auto max-w-xl px-6 py-24 text-center">
      <h1 className="font-serif text-3xl font-semibold">Сторінку не знайдено</h1>
      <p className="mt-3 text-muted-foreground">
        <a href="/projects" className="text-primary underline">
          До списку проєктів
        </a>
      </p>
    </main>
  )
}

export default function App() {
  return (
    <ErrorBoundary scope="app">
    <AuthProvider>
      <BrowserRouter>
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground">
          Перейти до вмісту
        </a>
        <Suspense fallback={<Spinner className="justify-center py-24" />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<RequireAuth />}>
            <Route path="/" element={<Navigate to="/projects" replace />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/:projectId" element={<ProjectLayout />}>
              <Route index element={<OverviewPage />} />
              <Route path="plan" element={<PlanAuditPage />} />
              <Route path="data" element={<DataPage />} />
              <Route path="codebook" element={<CodebookPage />} />
              <Route path="signals" element={<SignalsPage />} />
              <Route path="alternatives" element={<AlternativesPage />} />
              <Route path="wave2" element={<Wave2Page />} />
              <Route path="chat" element={<ChatPage />} />
              <Route path="knowledge" element={<KnowledgePage />} />
              <Route path="ideas" element={<IdeasPage />} />
              <Route path="competitors" element={<CompetitorsPage />} />
              <Route path="research" element={<ResearchPage />} />
              <Route path="decisions" element={<DecisionsPage />} />
              <Route path="report" element={<ReportPage />} />
              <Route path="insights" element={<InsightsPage />} />
              <Route path="methods" element={<MethodsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Route>
          <Route path="*" element={<NotFound />} />
        </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
    </ErrorBoundary>
  )
}
