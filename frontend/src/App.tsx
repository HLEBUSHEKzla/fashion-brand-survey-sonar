import { lazy, Suspense } from 'react'
import type React from 'react'
import { useEffect, useRef } from 'react'
import { ErrorBoundary, isChunkError, reloadOnceForNewBuild } from '@/components/ErrorBoundary'
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation, useNavigationType } from 'react-router-dom'
import { AuthProvider, useAuth } from '@/lib/auth'
import { Spinner } from '@/components/states'
import { LoginPage } from '@/modules/identity/LoginPage'
import { useTitle } from '@/lib/title'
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
const HomePage = page(() => import('@/path/HomePage'), 'HomePage')
const MapPage = page(() => import('@/path/MapPage'), 'MapPage')
const StepPage = page(() => import('@/path/StepPage'), 'StepPage')
const PreparePage = page(() => import('@/path/PreparePage'), 'PreparePage')
const MeetingPage = page(() => import('@/path/MeetingPage'), 'MeetingPage')
const SummaryPage = page(() => import('@/path/SummaryPage'), 'SummaryPage')
const WorkPage = page(() => import('@/path/WorkPage'), 'WorkPage')
const BookPage = page(() => import('@/path/BookPage'), 'BookPage')
const AskPage = page(() => import('@/path/AskPage'), 'AskPage')
const OpenQuestionsPage = page(() => import('@/path/OpenQuestionsPage'), 'OpenQuestionsPage')
const SettingsPage = page(() => import('@/modules/settings/SettingsPage'), 'SettingsPage')

function RequireAuth() {
  const { user, ready } = useAuth()
  const loc = useLocation()
  if (!ready) return <Spinner className="px-6 py-24 lg:px-16" label="Перевіряємо сесію…" />
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />
  return <Outlet />
}

/** Новий екран відкривається згори, а фокус переходить на вміст. «Назад» і якорі лишаємо браузеру та сторінкам. */
function RouteEffects() {
  const { pathname, hash } = useLocation()
  const type = useNavigationType()
  const prev = useRef(pathname)
  useEffect(() => {
    if (prev.current === pathname) return
    prev.current = pathname
    if (type === 'POP') return
    if (!hash) window.scrollTo(0, 0)
    document.getElementById('main')?.focus({ preventScroll: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname])
  return null
}

function NotFound() {
  useTitle('Сторінку не знайдено')

  return (
    <main id="main" className="page-fade px-6 py-16 lg:px-16">
      <h1 className="display-1">
        такої сторінки <em>немає</em>
      </h1>
      <p className="mt-6 text-lg">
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
        <RouteEffects />
        <Suspense fallback={<Spinner className="px-6 py-24 lg:px-16" />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<RequireAuth />}>
            <Route path="/" element={<Navigate to="/projects" replace />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/:projectId" element={<ProjectLayout />}>
              {/* шлях */}
              <Route index element={<HomePage />} />
              <Route path="map" element={<MapPage />} />
              <Route path="steps/:n" element={<StepPage />} />
              <Route path="steps/:n/prepare" element={<PreparePage />} />
              <Route path="steps/:n/meeting" element={<MeetingPage />} />
              <Route path="steps/:n/summary" element={<SummaryPage />} />
              <Route path="steps/:n/work/:block" element={<WorkPage />} />
              <Route path="book" element={<BookPage />} />
              <Route path="book/:page" element={<BookPage />} />
              <Route path="ask" element={<AskPage />} />
              <Route path="open-questions" element={<OpenQuestionsPage />} />
              {/* режим дослідника, адреси ті самі, що й були */}
              <Route path="overview" element={<OverviewPage />} />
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
