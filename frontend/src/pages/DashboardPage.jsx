import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertCircle, CalendarClock, Car, CheckCircle2, IndianRupee, Users } from 'lucide-react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

const COLORS = ['#2563eb', '#0ea5e9', '#10b981', '#f59e0b', '#64748b'];

export function DashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getDashboard().then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="p-6 text-red-600 text-sm">Failed to load dashboard: {error}</div>;
  if (!data) return <div className="p-6 text-slate-500 text-sm">Loading executive dashboard...</div>;

  const { kpis, charts, recent_activities } = data;

  const cards = [
    { label: 'Total Enquiries', value: kpis.total_enquiries, icon: Users, color: 'text-blue-600 bg-blue-50' },
    { label: 'High-Priority Leads', value: kpis.high_priority_leads, icon: AlertCircle, color: 'text-red-600 bg-red-50' },
    { label: 'Medium / Low Leads', value: `${kpis.medium_priority_leads} / ${kpis.low_priority_leads}`, icon: Activity, color: 'text-amber-600 bg-amber-50' },
    { label: 'Follow-ups Pending', value: kpis.followups_pending, icon: CalendarClock, color: 'text-blue-600 bg-blue-50' },
    { label: 'Follow-ups Completed', value: kpis.followups_completed, icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Test Rides Scheduled', value: kpis.test_rides_scheduled, icon: Car, color: 'text-blue-600 bg-blue-50' },
    { label: 'Finance Enquiries', value: kpis.finance_enquiries, icon: IndianRupee, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Pending Approvals', value: kpis.pending_approvals, icon: AlertCircle, color: 'text-amber-600 bg-amber-50' },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Executive Dealership Dashboard</h1>
        <p className="text-sm text-slate-500">Live CRM metrics, lead distribution, and autonomous agent performance.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="bg-white border border-slate-200 rounded-xl p-4 flex items-center justify-between">
              <div>
                <div className="text-xs font-medium text-slate-500">{c.label}</div>
                <div className="text-2xl font-semibold text-slate-900 mt-1">{c.value}</div>
              </div>
              <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${c.color}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Leads by Priority</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.leads_by_priority}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Monthly Enquiry & Conversion Trends</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="enquiries" stroke="#2563eb" strokeWidth={2} />
                <Line type="monotone" dataKey="conversions" stroke="#10b981" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Leads by Stage</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.leads_by_status}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Lead Source Distribution</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.lead_sources} dataKey="count" nameKey="name" outerRadius={85} label>
                  {charts.lead_sources.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Agent Tool Execution Statistics</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.agent_actions} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                <YAxis type="category" dataKey="tool" width={160} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Recent Agent Activities</h2>
          <div className="space-y-3">
            {recent_activities.map((a) => (
              <div key={a.id} className="p-3 rounded-lg border border-slate-100 bg-slate-50 flex items-start justify-between gap-3">
                <div>
                  <div className="text-sm font-medium text-slate-900">{a.customer_name}</div>
                  <div className="text-xs text-slate-600 mt-0.5">{a.final_outcome}</div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <Badge value={a.mode} />
                  <Badge value={a.verification_status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
