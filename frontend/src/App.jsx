import { useEffect, useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { api, getAuthToken, setAuthToken } from './services/api';
import { LoginPage } from './pages/LoginPage';
import { AdminPanelPage } from './pages/AdminPanelPage';
import { EmployeePanelPage } from './pages/EmployeePanelPage';
import { DashboardPage } from './pages/DashboardPage';
import { CustomerLeadsPage } from './pages/CustomerLeadsPage';
import { AgentCentrePage } from './pages/AgentCentrePage';
import { VoiceEngagementPage } from './pages/VoiceEngagementPage';
import { FollowupsPage } from './pages/FollowupsPage';
import { TestRidesPage } from './pages/TestRidesPage';
import { FinancePage } from './pages/FinancePage';
import { LogsPage } from './pages/LogsPage';
import { SettingsPage } from './pages/SettingsPage';

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [page, setPage] = useState('dashboard');
  const [agentMode, setAgentMode] = useState('FALLBACK');
  const [selectedAgentCustomerId, setSelectedAgentCustomerId] = useState(null);

  useEffect(() => {
    api.health().then((h) => setAgentMode(h.mode)).catch(() => {});
    if (getAuthToken()) {
      api
        .me()
        .then((u) => {
          setUser(u);
          setPage(u.role === 'ADMIN' ? 'admin-panel' : 'employee-panel');
        })
        .catch(() => setAuthToken(''))
        .finally(() => setAuthChecked(true));
    } else {
      setAuthChecked(true);
    }
  }, []);

  const handleLogin = (loggedInUser) => {
    setUser(loggedInUser);
    setPage(loggedInUser.role === 'ADMIN' ? 'admin-panel' : 'employee-panel');
  };

  const handleLogout = () => {
    setAuthToken('');
    setUser(null);
  };

  const openAgentForCustomer = (customerId) => {
    setSelectedAgentCustomerId(customerId);
    setPage('agent');
  };

  if (!authChecked) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading...</div>;
  }

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <div className="min-h-screen flex bg-slate-50">
      <Sidebar activePage={page} onSelect={setPage} agentMode={agentMode} user={user} onLogout={handleLogout} />
      <main className="flex-1 p-6 lg:p-8 overflow-y-auto">
        {page === 'admin-panel' && user.role === 'ADMIN' && <AdminPanelPage />}
        {page === 'employee-panel' && (
          <EmployeePanelPage
            user={user}
            onOpenLeads={() => setPage('leads')}
            onOpenVoice={() => setPage('voice')}
          />
        )}
        {page === 'dashboard' && <DashboardPage />}
        {page === 'leads' && <CustomerLeadsPage onSelectForAgent={openAgentForCustomer} />}
        {page === 'agent' && <AgentCentrePage initialCustomerId={selectedAgentCustomerId} />}
        {page === 'voice' && <VoiceEngagementPage />}
        {page === 'followups' && <FollowupsPage />}
        {page === 'test-rides' && <TestRidesPage />}
        {page === 'finance' && <FinancePage />}
        {page === 'logs' && <LogsPage />}
        {page === 'settings' && user.role === 'ADMIN' && <SettingsPage />}
      </main>
    </div>
  );
}
