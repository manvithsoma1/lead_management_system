import { useEffect, useState } from 'react';
import { Bot, Check, Pause, Play, RotateCcw, ShieldAlert, X } from 'lucide-react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function AgentCentrePage({ initialCustomerId }) {
  const [customers, setCustomers] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState(initialCustomerId || '');
  const [enquiryText, setEnquiryText] = useState('');
  const [agentStatus, setAgentStatus] = useState({ control_state: 'IDLE', mode: 'FALLBACK' });
  const [runResult, setRunResult] = useState(null);
  const [approvals, setApprovals] = useState([]);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const refreshAll = async () => {
    const [custs, scens, st, apps, lg] = await Promise.all([
      api.listCustomers(),
      api.getScenarios(),
      api.getAgentStatus(),
      api.listApprovals(),
      api.getAgentLogs(10),
    ]);
    setCustomers(custs);
    setScenarios(scens);
    setAgentStatus(st);
    setApprovals(apps);
    setLogs(lg);
    if (!selectedCustomerId && custs.length > 0) {
      setSelectedCustomerId(custs[0].id);
    }
  };

  useEffect(() => {
    refreshAll().catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (initialCustomerId) setSelectedCustomerId(initialCustomerId);
  }, [initialCustomerId]);

  const handleAnalyze = async () => {
    if (!selectedCustomerId) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.analyzeCustomer(Number(selectedCustomerId), enquiryText);
      setRunResult(res);
      await refreshAll();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleScenario = async (sc) => {
    setSelectedCustomerId(sc.customer_id);
    setEnquiryText(sc.enquiry_text);
    setLoading(true);
    setError('');
    try {
      const res = await api.analyzeCustomer(sc.customer_id, sc.enquiry_text);
      setRunResult(res);
      await refreshAll();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handlePause = async () => {
    await api.pauseAgent();
    refreshAll();
  };

  const handleResume = async () => {
    const res = await api.resumeAgent();
    if (res.run_id) setRunResult(res);
    refreshAll();
  };

  const handleApproval = async (id, approve) => {
    if (approve) await api.approveAction(id);
    else await api.rejectAction(id);
    refreshAll();
  };

  const currentCustomer = customers.find((c) => c.id === Number(selectedCustomerId));
  const pendingApprovals = approvals.filter((a) => a.status === 'PENDING');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">AI Agent Centre — EV Sales Intelligence Agent</h1>
          <p className="text-sm text-slate-500">
            Autonomous Observe → Understand → Reason → Decide → Execute → Verify → Adapt orchestration.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge value={agentStatus.control_state} />
          <Badge value={agentStatus.mode} />
          <button
            onClick={handlePause}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-slate-200 rounded-lg hover:bg-slate-100"
          >
            <Pause className="w-3.5 h-3.5" /> Pause
          </button>
          <button
            onClick={handleResume}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-slate-200 rounded-lg hover:bg-slate-100"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Resume
          </button>
        </div>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg">{error}</div>}

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="text-sm font-semibold text-slate-900">One-Click Demonstration Scenarios</div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
          {scenarios.map((sc) => (
            <button
              key={sc.key}
              onClick={() => handleScenario(sc)}
              disabled={loading}
              className="text-left p-3 rounded-lg border border-slate-200 hover:border-blue-400 hover:bg-blue-50/40 transition"
            >
              <div className="text-xs font-semibold text-blue-700">{sc.title}</div>
              <div className="text-xs text-slate-600 mt-1 line-clamp-3">{sc.description}</div>
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Bot className="w-4 h-4 text-blue-600" /> Launch Autonomous Analysis
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Select Customer</label>
            <select
              value={selectedCustomerId}
              onChange={(e) => setSelectedCustomerId(e.target.value)}
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-white"
            >
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.customer_code} — {c.full_name} ({c.lead_priority})
                </option>
              ))}
            </select>
          </div>
          {currentCustomer && (
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-1">
              <div><strong>Model:</strong> {currentCustomer.preferred_model || 'Unspecified'}</div>
              <div><strong>Budget:</strong> {currentCustomer.budget ? `₹${Number(currentCustomer.budget).toLocaleString('en-IN')}` : 'Unspecified'}</div>
              <div><strong>Timeline:</strong> {currentCustomer.purchase_timeline || 'Unspecified'}</div>
              <div><strong>Consent:</strong> <Badge value={currentCustomer.consent_status} /></div>
            </div>
          )}
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Enquiry / New Signal (Optional)</label>
            <textarea
              rows={3}
              value={enquiryText}
              onChange={(e) => setEnquiryText(e.target.value)}
              placeholder="Enter customer enquiry or leave blank to evaluate current CRM context..."
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
            />
          </div>
          <button
            onClick={handleAnalyze}
            disabled={loading || !selectedCustomerId}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50"
          >
            <Play className="w-4 h-4" /> {loading ? 'Executing Agent Loop...' : 'Start Agent Analysis'}
          </button>
        </div>

        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Live Decision & Execution Trace</h2>
            {runResult && <Badge value={runResult.verification_status || runResult.status} />}
          </div>
          {runResult ? (
            <div className="space-y-3 text-sm">
              <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                <div className="text-xs font-semibold text-slate-500 uppercase">Observation</div>
                <p className="text-slate-800 mt-1">{runResult.observation_summary}</p>
              </div>
              <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg">
                <div className="text-xs font-semibold text-blue-700 uppercase">Decision Explanation</div>
                <p className="text-slate-900 mt-1">{runResult.decision_explanation}</p>
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-500 uppercase mb-1.5">Tools Selected & Execution Details</div>
                <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                  {(runResult.execution_results || []).map((item, i) => {
                    const r = item.result || {};
                    const ok = r.ok !== false;
                    return (
                      <div key={i} className="p-2 bg-slate-50 border border-slate-200 rounded-lg text-xs flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-mono font-semibold text-slate-800">{i + 1}. {item.tool}</span>
                          {r.action_id && <span className="ml-2 text-slate-500">({r.action_id})</span>}
                          {r.estimated_monthly_emi && <span className="ml-2 text-blue-700 font-medium">EMI: ₹{Number(r.estimated_monthly_emi).toLocaleString('en-IN')}/mo</span>}
                          {r.lead_priority && <span className="ml-2 text-slate-700">Priority: {r.lead_priority} ({r.score}/100)</span>}
                          {r.booking_date && <span className="ml-2 text-slate-700">Slot: {r.booking_date} {r.booking_time}</span>}
                          {r.due_date && <span className="ml-2 text-slate-700">Due: {r.due_date}</span>}
                          {r.error && <span className="ml-2 text-red-600">{r.error}</span>}
                        </div>
                        <Badge value={ok ? (r.verified ? 'VERIFIED' : 'SUCCESS') : 'FAILED'} />
                      </div>
                    );
                  })}
                </div>
              </div>
              <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg">
                <div className="text-xs font-semibold text-emerald-700 uppercase">Final Outcome</div>
                <p className="text-slate-900 mt-1">{runResult.final_outcome}</p>
              </div>
            </div>
          ) : (
            <div className="text-sm text-slate-500 py-8 text-center">
              Select a customer or click a demonstration scenario above to run the autonomous agent.
            </div>
          )}
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <ShieldAlert className="w-4 h-4 text-amber-600" /> Human Approval Queue ({pendingApprovals.length} Pending)
        </div>
        {pendingApprovals.length === 0 ? (
          <p className="text-xs text-slate-500">No pending external actions requiring manager approval.</p>
        ) : (
          <div className="space-y-2.5">
            {pendingApprovals.map((a) => (
              <div key={a.id} className="p-3 border border-amber-200 bg-amber-50/40 rounded-lg flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-0.5">
                  <div className="text-sm font-medium text-slate-900">
                    {a.customer_name} · <Badge value={a.action_type} />
                  </div>
                  <div className="text-xs text-slate-700">{a.reason}</div>
                  {a.payload?.message && <div className="text-xs text-slate-500 italic">"{a.payload.message}"</div>}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleApproval(a.id, true)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 bg-emerald-600 text-white text-xs font-medium rounded-lg hover:bg-emerald-700"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    onClick={() => handleApproval(a.id, false)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 bg-red-600 text-white text-xs font-medium rounded-lg hover:bg-red-700"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Recent Agent Action History</h2>
        <div className="space-y-2">
          {logs.slice(0, 5).map((l) => (
            <div key={l.id} className="p-3 border border-slate-200 rounded-lg text-xs flex flex-wrap justify-between gap-2">
              <div>
                <span className="font-semibold text-slate-900">{l.customer_name}</span> — {l.final_outcome}
              </div>
              <div className="flex items-center gap-1.5">
                <Badge value={l.mode} />
                <Badge value={l.verification_status} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
