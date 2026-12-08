/**
 * App shell: auth gate (token -> /auth/me), navigation and routes. Implemented pages: Dashboard, Tool Center,
 * Task Monitor, Results Viewer, Workflows, Run detail, Operations. The remaining planned pages are listed in
 * PLANNED and shown as disabled nav entries until their backends exist.
 * Tests: src/__tests__/app.test.tsx
 */
import { useEffect, useState } from 'react';
import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { api, getToken, setToken } from './api/client';
import Dashboard from './pages/Dashboard';
import Login from './pages/Login';
import ResultsViewer from './pages/ResultsViewer';
import TaskMonitor from './pages/TaskMonitor';
import ToolCenter from './pages/ToolCenter';
import Workflows from './pages/Workflows';
import RunDetail from './pages/RunDetail';
import Operations from './pages/Operations';

export const ROUTES = ['Dashboard', 'ToolCenter', 'TaskMonitor', 'ResultsViewer', 'Workflows', 'RunDetail', 'Operations'];
export const PLANNED = ['ProjectCatalog', 'InvestigationWorkspace', 'EntityExplorer', 'InteractiveGraph',
  'TimelineViewer', 'EvidenceViewer', 'ReportsCenter', 'SystemSettings', 'IntegrationSettings', 'SecuritySettings', 'LogsViewer'];

export default function App() {
  const [user, setUser] = useState<{ email: string } | null>(null);
  const [checked, setChecked] = useState(false);
  const refresh = () => (getToken() ? api.me().then(setUser).catch(() => setUser(null)) : Promise.resolve(setUser(null))).finally(() => setChecked(true));
  useEffect(() => { refresh(); }, []);
  if (!checked) return null;
  if (!user) return <Login onDone={refresh} />;
  return (
    <BrowserRouter>
      <div className="layout">
        <nav>
          <div className="brand">UIP</div>
          <NavLink to="/">Dashboard</NavLink><NavLink to="/tasks">Task Monitor</NavLink><NavLink to="/tools">Tool Center</NavLink>
          <NavLink to="/workflows">Workflows</NavLink><NavLink to="/operations">Operations</NavLink>
          <div className="planned">{PLANNED.map(p => <span key={p} title="Not implemented yet">{p}</span>)}</div>
          <div className="who">{user.email}<button className="link" onClick={() => api.logout().finally(() => { setToken(null); setUser(null); })}>Sign out</button></div>
        </nav>
        <main>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/tasks" element={<TaskMonitor />} />
            <Route path="/tasks/:id" element={<ResultsViewer />} />
            <Route path="/tools" element={<ToolCenter />} />
            <Route path="/workflows" element={<Workflows />} />
            <Route path="/runs/:id" element={<RunDetail />} />
            <Route path="/operations" element={<Operations />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
