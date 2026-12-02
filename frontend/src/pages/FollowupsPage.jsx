import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function FollowupsPage() {
  const [tasks, setTasks] = useState([]);

  const load = () => api.listFollowups().then(setTasks);
  useEffect(() => {
    load();
  }, []);

  const updateStatus = async (id, status) => {
    await api.updateFollowup(id, { status });
    load();
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Autonomous Follow-up Tasks</h1>
        <p className="text-sm text-slate-500">Scheduled, overdue, and completed customer follow-up actions.</p>
      </div>
      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Task Description</th>
              <th className="px-4 py-3">Due Date</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Assigned To</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tasks.map((t) => (
              <tr key={t.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium text-slate-900">{t.customer_name}</td>
                <td className="px-4 py-3 text-slate-700 max-w-md">{t.task_description}</td>
                <td className="px-4 py-3 text-slate-700">{t.due_date}</td>
                <td className="px-4 py-3"><Badge value={t.priority} /></td>
                <td className="px-4 py-3"><Badge value={t.status} /></td>
                <td className="px-4 py-3 text-xs text-slate-600">{t.assigned_employee}</td>
                <td className="px-4 py-3 text-right">
                  {t.status !== 'COMPLETED' && t.status !== 'CANCELLED' && (
                    <button
                      onClick={() => updateStatus(t.id, 'COMPLETED')}
                      className="text-xs font-medium text-blue-600 hover:underline"
                    >
                      Mark Completed
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
