import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function SettingsPage() {
  const [settings, setSettings] = useState(null);
  const [rate, setRate] = useState(9.5);
  const [model, setModel] = useState('gpt-4o-mini');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setRate(s.finance_default_interest_rate);
      setModel(s.openai_model);
    });
  }, []);

  const save = async (e) => {
    e.preventDefault();
    await api.updateSettings({ finance_default_interest_rate: Number(rate), openai_model: model });
    setMsg('Settings updated.');
  };

  const reseed = async () => {
    const r = await api.reseed();
    setMsg(`Database seed verified (${r.seeded.customers} customers, ${r.seeded.vehicles} EV models).`);
  };

  if (!settings) return <div className="text-sm text-slate-500">Loading settings...</div>;

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">System Settings</h1>
        <p className="text-sm text-slate-500">Configure LLM provider mode, default finance interest rate, and demo data.</p>
      </div>

      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-lg">{msg}</div>}

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3 text-sm">
        <div className="flex justify-between">
          <span className="text-slate-600">LLM API Key Status:</span>
          <Badge value={settings.llm_enabled ? 'LLM' : 'FALLBACK'} />
        </div>
        <div className="flex justify-between">
          <span className="text-slate-600">OpenAI-Compatible Base URL:</span>
          <span className="font-mono text-xs">{settings.openai_base_url}</span>
        </div>
      </div>

      <form onSubmit={save} className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Default Finance Interest Rate (% p.a.)</label>
          <input type="number" step="0.1" value={rate} onChange={(e) => setRate(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Configured LLM Model</label>
          <input value={model} onChange={(e) => setModel(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div className="flex gap-3">
          <button type="submit" className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700">
            Save Configuration
          </button>
          <button type="button" onClick={reseed} className="px-4 py-2 border border-slate-200 text-sm font-medium rounded-lg hover:bg-slate-50">
            Verify / Re-run Seed Data
          </button>
        </div>
      </form>
    </div>
  );
}
