import {
  Activity,
  Bot,
  CalendarClock,
  Car,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Mic,
  Settings,
  ShieldCheck,
  UserCheck,
  Users,
  Zap,
} from 'lucide-react';
import { Badge } from './Badge';

export function Sidebar({ activePage, onSelect, agentMode, user, onLogout }) {
  const isAdmin = user?.role === 'ADMIN';

  const navItems = [
    ...(isAdmin
      ? [{ id: 'admin-panel', label: 'Admin Panel', icon: ShieldCheck }]
      : [{ id: 'employee-panel', label: 'Employee Panel', icon: UserCheck }]),
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'leads', label: 'Customer Leads', icon: Users },
    { id: 'agent', label: 'AI Agent Centre', icon: Bot },
    { id: 'voice', label: 'Voice Engagement', icon: Mic },
    { id: 'followups', label: 'Follow-up Tasks', icon: CalendarClock },
    { id: 'test-rides', label: 'Test Rides', icon: Car },
    { id: 'finance', label: 'Finance Enquiries', icon: IndianRupee },
    { id: 'logs', label: 'Agent Activity Logs', icon: Activity },
    ...(isAdmin ? [{ id: 'settings', label: 'Settings', icon: Settings }] : []),
  ];

  return (
    <aside className="w-64 bg-white border-r border-slate-200 flex flex-col min-h-screen shrink-0">
      <div className="px-5 py-5 border-b border-slate-200 flex items-center gap-2.5">
        <div className="w-9 h-9 rounded-lg bg-blue-600 text-white flex items-center justify-center">
          <Zap className="w-5 h-5" />
        </div>
        <div>
          <div className="font-semibold text-sm text-slate-900 leading-tight">EV Sales AI</div>
          <div className="text-xs text-slate-500">Dealership Intelligence</div>
        </div>
      </div>

      <nav className="flex-1 p-3 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? 'bg-blue-50 text-blue-700 border border-blue-200'
                  : 'text-slate-700 hover:bg-slate-100 border border-transparent'
              }`}
            >
              <Icon className={`w-4 h-4 ${active ? 'text-blue-600' : 'text-slate-500'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-200 text-xs text-slate-600 space-y-3">
        {user && (
          <div className="flex items-center justify-between">
            <div>
              <div className="font-semibold text-slate-900">{user.full_name}</div>
              <div className="text-[11px] text-slate-500">{user.designation}</div>
            </div>
            <Badge value={user.role} />
          </div>
        )}
        <div className="flex items-center justify-between">
          <span>Agent Mode</span>
          <span
            className={`px-2 py-0.5 rounded font-medium ${
              agentMode === 'LLM' ? 'bg-blue-50 text-blue-700' : 'bg-amber-50 text-amber-700'
            }`}
          >
            {agentMode || 'FALLBACK'}
          </span>
        </div>
        <button
          onClick={onLogout}
          className="w-full inline-flex items-center justify-center gap-1.5 py-1.5 border border-slate-200 rounded-lg text-slate-700 hover:bg-slate-100 font-medium"
        >
          <LogOut className="w-3.5 h-3.5" /> Sign Out
        </button>
      </div>
    </aside>
  );
}
