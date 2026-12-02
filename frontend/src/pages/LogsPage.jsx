import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function LogsPage() {
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    api.getAgentLogs(50).then(setLogs);
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Agent Activity & Verification Logs</h1>
        <p className="text-sm text-slate-500">Full audit trail of observations, tool selections, execution results, and verification status.</p>
      </div>
      <div className="space-y-4">
        {logs.map((l) => (
          <div key={l.id} className="bg-white border border-slate-200 rounded-xl p-5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold text-sm text-slate-900">
                {l.customer_name} <span className="text-xs font-mono text-slate-400 ml-1">({l.run_id})</span>
              </div>
              <div className="flex items-center gap-2">
                <Badge value={l.mode} />
                <Badge value={l.verification_status} />
              </div>
            </div>
            <div className="text-xs text-slate-600"><strong>Observation:</strong> {l.observation_summary}</div>
            <div className="text-xs text-slate-800"><strong>Decision:</strong> {l.decision_explanation}</div>
            <div className="flex flex-wrap gap-1.5">
              {(l.selected_tools || []).map((t, idx) => (
                <span key={idx} className="px-2 py-0.5 bg-slate-100 border border-slate-200 rounded text-[11px] font-mono">
                  {t}
                </span>
              ))}
            </div>
            <div className="text-xs text-emerald-700 font-medium">Outcome: {l.final_outcome}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
