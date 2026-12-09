import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  ClipboardCheck,
  Database,
  HeartPulse,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Settings,
} from 'lucide-react';
import { Heading, Skeleton, Text } from './components/atoms';
import { ErrorBoundary } from './components/ErrorBoundary';
import { GlobalSearch } from './components/molecules';
import { AdminSidebar, AdminTopbar } from './components/organisms';
import { AdminTemplate } from './components/templates';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ConfirmProvider, useConfirm } from './context/ConfirmContext';
import { ToastProvider } from './context/ToastContext';
import { usePersistedState } from './hooks/usePersistedState';
import { AdminSettingsPage } from './pages/AdminSettingsPage';
import { DailyCheckPage } from './pages/DailyCheckPage';
import { DashboardPage } from './pages/DashboardPage';
import { LoginPage } from './pages/LoginPage';
import { MasterQuestionsPage } from './pages/MasterQuestionsPage';
import { MastersPage } from './pages/MastersPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { getInitials } from './utils/format';

const PAGE_TITLES = {
  dashboard: {
    title: 'Fit-To-Work & Fatigue Compliance Dashboard',
    subtitle: 'Monitor daily pre-shift readiness, fatigue & illness alerts, and employees not yet checked',
  },
  daily_check: {
    title: 'Daily Fit-To-Work Pre-Shift Check',
    subtitle: 'Randomized daily health & fatigue questionnaire (English & Bahasa Indonesia) before starting work',
  },
  monitoring: {
    title: 'Team & Site Fit-To-Work Monitoring',
    subtitle: 'Inspect employee fitness results, view missing checks, and record supervisor/HSE clearance actions',
  },
  questions: {
    title: 'Master Questions & Answer Choices (EN / ID)',
    subtitle: 'Manage bilingual questions, toggle active/inactive items, and configure daily randomization rules',
  },
  masters: {
    title: 'Operational Sites & Departments',
    subtitle: 'Manage site locations and company departments',
  },
  settings: {
    title: 'Users, Superiors, Passwords & Dynamic Roles',
    subtitle: 'Manage employee accounts, assign reporting superiors, reset passwords, and configure RBAC',
  },
};

function AuthenticatedShell() {
  const { user, logout, hasPermission } = useAuth();
  const confirm = useConfirm();

  const canDashboard = hasPermission('dashboard:view') || hasPermission('ftw:view_team') || hasPermission('ftw:view_all');
  const canDailyCheck = hasPermission('ftw:submit');
  const canMonitoring = hasPermission('ftw:view_team') || hasPermission('ftw:view_all');
  const canMasterQ = hasPermission('ftw:master_manage') || hasPermission('ftw:view_all');
  const canMasters = hasPermission('master:manage');
  const canSettings = hasPermission('rbac:manage');

  const defaultTab = canDashboard ? 'dashboard' : 'daily_check';

  const [activeTab, setActiveTab] = usePersistedState('active_tab', defaultTab, 'tab');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [jumpSearch, setJumpSearch] = useState({ tab: '', term: '', nonce: 0 });

  useEffect(() => {
    const allowed = new Set();
    if (canDashboard) allowed.add('dashboard');
    if (canDailyCheck) allowed.add('daily_check');
    if (canMonitoring) allowed.add('monitoring');
    if (canMasterQ) allowed.add('questions');
    if (canMasters) allowed.add('masters');
    if (canSettings) allowed.add('settings');

    if (allowed.size > 0 && !allowed.has(activeTab)) {
      setActiveTab(defaultTab);
    }
  }, [activeTab, canDashboard, canDailyCheck, canMonitoring, canMasterQ, canMasters, canSettings, defaultTab, setActiveTab]);

  const handleGlobalSearchSelect = (targetTab, searchTerm) => {
    setActiveTab(targetTab);
    setJumpSearch({ tab: targetTab, term: searchTerm, nonce: Date.now() });
  };

  const handleLogout = async () => {
    const ok = await confirm({
      title: 'Sign Out of SafeFit?',
      message: 'Are you sure you want to sign out of your Fit-To-Work account?',
      confirmLabel: 'Sign Out',
      variant: 'danger',
    });
    if (ok) logout();
  };

  const sidebarGroups = useMemo(() => {
    const opsItems = [];
    if (canDashboard) opsItems.push({ key: 'dashboard', label: 'HSE Dashboard', icon: LayoutDashboard });
    if (canDailyCheck) opsItems.push({ key: 'daily_check', label: 'Daily Fit-To-Work', icon: HeartPulse });
    if (canMonitoring) opsItems.push({ key: 'monitoring', label: 'Team & Site Monitor', icon: Activity });

    const sysItems = [];
    if (canMasterQ) sysItems.push({ key: 'questions', label: 'Master Q&A Bank', icon: HelpCircle });
    if (canMasters) sysItems.push({ key: 'masters', label: 'Sites & Departments', icon: Database });
    if (canSettings) sysItems.push({ key: 'settings', label: 'Users & Roles', icon: Settings });
    sysItems.push({ key: 'logout', label: 'Sign Out', icon: LogOut });

    return [
      { title: 'Fit-To-Work Operations', items: opsItems },
      { title: 'Masters & Admin', items: sysItems },
    ];
  }, [canDashboard, canDailyCheck, canMonitoring, canMasterQ, canMasters, canSettings]);

  const handleNavSelect = (key) => {
    if (key === 'logout') {
      handleLogout();
      return;
    }
    setActiveTab(key);
  };

  const meta = PAGE_TITLES[activeTab] || PAGE_TITLES.daily_check;

  return (
    <AdminTemplate
      sidebar={
        <AdminSidebar
          brandName="SafeFit"
          brandIcon={ClipboardCheck}
          groups={sidebarGroups}
          activeKey={activeTab}
          onSelect={handleNavSelect}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
          user={{
            initials: getInitials(user.full_name),
            name: user.full_name,
            role: (user.roles || []).map((r) => r.name).join(', ') || 'Employee',
          }}
        />
      }
      topbar={
        <AdminTopbar
          searchSlot={<GlobalSearch onSelectResult={handleGlobalSearchSelect} />}
          primaryActionLabel="Fill Daily FTW"
          onPrimaryAction={() => setActiveTab('daily_check')}
          onNotificationClick={() => setActiveTab(canMonitoring ? 'monitoring' : 'daily_check')}
          hasUnreadNotifications={false}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />
      }
      pageHeader={
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Heading as="h1" size="lg">
              {meta.title}
            </Heading>
            <Text size="sm" tone="muted" className="mt-0.5">
              {meta.subtitle}
            </Text>
          </div>
        </div>
      }
    >
      <div key={activeTab} className="page-enter">
        {activeTab === 'dashboard' && <DashboardPage onNavigate={setActiveTab} />}
        {activeTab === 'daily_check' && <DailyCheckPage />}
        {activeTab === 'monitoring' && (
          <MonitoringPage
            initialSearch={jumpSearch.tab === 'monitoring' ? jumpSearch.term : ''}
            searchNonce={jumpSearch.tab === 'monitoring' ? jumpSearch.nonce : 0}
          />
        )}
        {activeTab === 'questions' && (
          <MasterQuestionsPage
            initialSearch={jumpSearch.tab === 'questions' ? jumpSearch.term : ''}
            searchNonce={jumpSearch.tab === 'questions' ? jumpSearch.nonce : 0}
          />
        )}
        {activeTab === 'masters' && <MastersPage />}
        {activeTab === 'settings' && <AdminSettingsPage />}
      </div>
    </AdminTemplate>
  );
}

function AppGate() {
  const { isAuthenticated, initializing } = useAuth();
  if (initializing) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center p-6">
        <div className="w-full max-w-[360px] bg-surface shadow-sm p-6 flex flex-col gap-3">
          <Skeleton className="h-6 w-36" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      </div>
    );
  }
  return isAuthenticated ? <AuthenticatedShell /> : <LoginPage />;
}

export default function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <AuthProvider>
          <ConfirmProvider>
            <AppGate />
          </ConfirmProvider>
        </AuthProvider>
      </ToastProvider>
    </ErrorBoundary>
  );
}
