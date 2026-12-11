import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './api/queryClient';
import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { App as AntApp, ConfigProvider, theme, Spin } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import { ErrorBoundary } from './components/ErrorBoundary';
import { ThemeProvider } from './theme/ThemeProvider';
import { useTheme } from './theme/themeContext';
import { componentTheme } from './theme/tokens';

// Lazy load pages to avoid import issues with type-only declarations
const Dashboard = lazy(() => import('./pages/Dashboard'));
const NotebookList = lazy(() => import('./pages/NotebookList'));
const NotebookDetail = lazy(() => import('./pages/NotebookDetail'));
const LiteratureNotebook = lazy(() => import('./pages/LiteratureNotebook'));
const HandoverPage = lazy(() => import('./pages/HandoverPage'));
const StudyList = lazy(() => import('./pages/StudyList'));
const StudyDetail = lazy(() => import('./pages/StudyDetail'));
const WritingWorkbench = lazy(() => import('./pages/WritingWorkbench'));
const CompetitorDashboard = lazy(() => import('./pages/CompetitorDashboard'));
const CompetitorDetail = lazy(() => import('./pages/CompetitorDetail'));
const TargetAnalysis = lazy(() => import('./pages/TargetAnalysis'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const LoginPage = lazy(() => import('./pages/LoginPage'));
const GlobalSearchPage = lazy(() => import('./pages/GlobalSearchPage'));
const ExperimentList = lazy(() => import('./pages/ExperimentList'));
const ExperimentDetail = lazy(() => import('./pages/ExperimentDetail'));
const CompoundList = lazy(() => import('./pages/CompoundList'));
const PVDashboard = lazy(() => import('./pages/PVDashboard'));
const ICSRList = lazy(() => import('./pages/ICSRList'));
const SignalList = lazy(() => import('./pages/SignalList'));
const ProjectList = lazy(() => import('./pages/ProjectList'));
const ProjectDetail = lazy(() => import('./pages/ProjectDetail'));
const QualityDashboard = lazy(() => import('./pages/QualityDashboard'));
const LIMSPage = lazy(() => import('./pages/LIMSPage'));
const RegulatoryPage = lazy(() => import('./pages/RegulatoryPage'));
const TriageWorkbench = lazy(() => import('./pages/TriageWorkbench'));
const InventoryEquipmentPage = lazy(() => import('./pages/InventoryEquipmentPage'));
const GovernancePage = lazy(() => import('./pages/GovernancePage'));
const AgentWorkbench = lazy(() => import('./pages/AgentWorkbench'));
import AppLayout from './components/AppLayout';
import RequireAuth from './components/RequireAuth';


function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}><AppContent /></QueryClientProvider>
    </ThemeProvider>
  );
}

function AppContent() {
  const { themeMode, tokens } = useTheme();
  const algorithm = themeMode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm;

  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm,
        token: tokens.ant,
        components: componentTheme,
      }}
    >
      <AntApp>
      <BrowserRouter>
        <ErrorBoundary>
          <Suspense fallback={<div className="aikg-page-inner flex! justify-center! py-16!" role="status" aria-label="页面加载中"><Spin /></div>}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route element={<RequireAuth />}>
              <Route element={<AppLayout />}>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/agents" element={<AgentWorkbench />} />
                <Route path="/notebooks" element={<NotebookList />} />
                <Route path="/notebook/:id" element={<NotebookDetail />} />
                <Route path="/literature" element={<LiteratureNotebook />} />
                <Route path="/notebook/:id/handover" element={<HandoverPage />} />
                <Route path="/studies" element={<StudyList />} />
                <Route path="/studies/:id" element={<StudyDetail />} />
                <Route path="/writing" element={<WritingWorkbench />} />
                <Route path="/competitor" element={<CompetitorDashboard />} />
                <Route path="/competitor/:id" element={<CompetitorDetail />} />
                <Route path="/competitor/analysis" element={<TargetAnalysis />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/search" element={<GlobalSearchPage />} />
                <Route path="/experiments" element={<ExperimentList />} />
                <Route path="/experiments/:id" element={<ExperimentDetail />} />
                <Route path="/compounds" element={<CompoundList />} />
                <Route path="/safety" element={<PVDashboard />} />
                <Route path="/safety/icsr" element={<ICSRList />} />
                <Route path="/safety/signals" element={<SignalList />} />
                <Route path="/governance" element={<GovernancePage />} />
                <Route path="/pv" element={<Navigate to="/safety" replace />} />
                <Route path="/pv/icsr" element={<Navigate to="/safety/icsr" replace />} />
                <Route path="/pv/signals" element={<Navigate to="/safety/signals" replace />} />
                <Route path="/projects" element={<ProjectList />} />
                <Route path="/projects/:id" element={<ProjectDetail />} />
                <Route path="/quality" element={<QualityDashboard />} />
                <Route path="/lims" element={<LIMSPage />} />
                <Route path="/regulatory" element={<RegulatoryPage />} />
                <Route path="/regulatory/triage" element={<TriageWorkbench />} />
                <Route path="/inventory" element={<InventoryEquipmentPage />} />
              </Route>
              </Route>
            </Routes>
          </Suspense>
        </ErrorBoundary>
      </BrowserRouter>
      </AntApp>
    </ConfigProvider>
  );
}

export default App;
