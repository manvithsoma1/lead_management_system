import { useEffect, useState } from 'react';
import { CalendarClock, Car, UserCheck } from 'lucide-react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function EmployeePanelPage({ user, onOpenLeads, onOpenVoice }) {
  const [followups, setFollowups] = useState([]);
  const [testRides, setTestRides] = useState([]);

  const load = () => {
    api.listFollowups().then(setFollowups);
    api.listTestRides().then(setTestRides);
  };

  useEffect(() => {
    load();
  }, []);

  const myTasks = followups.filter(
    (f) => f.assigned_employee.toLowerCase().includes(user.full_name.split(' ')[0].toLowerCase()) || f.status === 'PENDING'
  );

  const completeTask = async (id) => {
    await api.updateFollowup(id, { status: 'COMPLETED' });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <UserCheck className="w-6 h-6 text-emerald-600" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Employee Workspace — {user.full_name}</h1>
            <p className="text-sm text-slate-500">{user.designation} · Assigned follow-ups, test rides, and lead punching.</p>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={onOpenLeads} className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700">
            Punch / Import Leads
          </button>
          <button onClick={onOpenVoice} className="px-4 py-2 border border-slate-200 text-sm font-medium rounded-lg hover:bg-slate-100">
            Voice Engagement
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <CalendarClock className="w-4 h-4 text-blue-600" /> My Follow-up Queue ({myTasks.length})
          </div>
          <div className="space-y-2.5">
            {myTasks.slice(0, 8).map((t) => (
              <div key={t.id} className="p-3 border border-slate-200 rounded-lg text-xs flex items-center justify-between gap-2">
                <div>
                  <div className="font-semibold text-slate-900">{t.customer_name} · Due {t.due_date}</div>
                  <div className="text-slate-600 mt-0.5">{t.task_description}</div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Badge value={t.status} />
                  {t.status !== 'COMPLETED' && t.status !== 'CANCELLED' && (
                    <button onClick={() => completeTask(t.id)} className="text-blue-600 hover:underline font-medium">
                      Done
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Car className="w-4 h-4 text-emerald-600" /> Upcoming Test Rides ({testRides.length})
          </div>
          <div className="space-y-2.5">
            {testRides.map((r) => (
              <div key={r.id} className="p-3 border border-slate-200 rounded-lg text-xs flex items-center justify-between">
                <div>
                  <div className="font-semibold text-slate-900">{r.customer_name} — {r.vehicle_model}</div>
                  <div className="text-slate-500">{r.booking_date} at {r.booking_time}</div>
                </div>
                <Badge value={r.status} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
