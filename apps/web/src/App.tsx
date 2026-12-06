import { useEffect, useMemo, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ApiClient } from './api/client';
import type { User } from './api/types';
import { Layout } from './components/Layout';
import { ClaimsPage } from './pages/ClaimsPage';
import { DashboardPage } from './pages/DashboardPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { EvaluationsPage } from './pages/EvaluationsPage';
import { LoginPage } from './pages/LoginPage';
import { WorkflowDetailPage } from './pages/WorkflowDetailPage';
import { WorkflowsPage } from './pages/WorkflowsPage';

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem('careflow_token'));
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(Boolean(token));
  const api = useMemo(() => new ApiClient(token), [token]);

  useEffect(() => {
    if (!token) return;
    api.me()
      .then(setUser)
      .catch(() => logout())
      .finally(() => setBooting(false));
  }, [api, token]);

  async function login(email: string, password: string) {
    const unauthenticated = new ApiClient(null);
    const nextToken = await unauthenticated.login(email, password);
    localStorage.setItem('careflow_token', nextToken);
    setToken(nextToken);
  }

  function logout() {
    localStorage.removeItem('careflow_token');
    setToken(null);
    setUser(null);
  }

  if (!token) return <LoginPage onLogin={login} />;
  if (booting || !user) return <div className="loading-screen">Loading CareFlow…</div>;

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout user={user} onLogout={logout} />}>
          <Route index element={<DashboardPage api={api} />} />
          <Route path="workflows" element={<WorkflowsPage api={api} />} />
          <Route path="workflows/:id" element={<WorkflowDetailPage api={api} role={user.role} />} />
          <Route path="documents" element={<DocumentsPage api={api} role={user.role} />} />
          <Route path="claims" element={<ClaimsPage api={api} />} />
          <Route path="evaluations" element={<EvaluationsPage api={api} role={user.role} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
