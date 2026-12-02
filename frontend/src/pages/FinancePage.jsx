import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function FinancePage() {
  const [enquiries, setEnquiries] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [calcForm, setCalcForm] = useState({ customer_id: '', vehicle_model: 'Ather 450X', down_payment: 30000, tenure_months: 36 });
  const [calcResult, setCalcResult] = useState(null);

  const load = () => {
    api.listFinance().then(setEnquiries);
    api.listCustomers().then((c) => {
      setCustomers(c);
      if (!calcForm.customer_id && c.length > 0) setCalcForm((f) => ({ ...f, customer_id: c[0].id }));
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleCalc = async (e) => {
    e.preventDefault();
    const res = await api.calculateFinance({
      ...calcForm,
      customer_id: Number(calcForm.customer_id),
      down_payment: Number(calcForm.down_payment),
      tenure_months: Number(calcForm.tenure_months),
    });
    setCalcResult(res);
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Finance Assistance & Indicative EMI</h1>
        <p className="text-sm text-slate-500">All EMI figures are indicative estimates only and do not constitute loan approval.</p>
      </div>

      <form onSubmit={handleCalc} className="bg-white border border-slate-200 rounded-xl p-5 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Customer</label>
          <select value={calcForm.customer_id} onChange={(e) => setCalcForm({ ...calcForm, customer_id: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm bg-white">
            {customers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">EV Model</label>
          <select value={calcForm.vehicle_model} onChange={(e) => setCalcForm({ ...calcForm, vehicle_model: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm bg-white">
            <option value="Ather 450X">Ather 450X</option>
            <option value="Ola S1 Pro">Ola S1 Pro</option>
            <option value="TVS iQube ST">TVS iQube ST</option>
            <option value="Bajaj Chetak Premium">Bajaj Chetak Premium</option>
            <option value="Tata Tiago.ev">Tata Tiago.ev</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Down Payment (₹)</label>
          <input type="number" value={calcForm.down_payment} onChange={(e) => setCalcForm({ ...calcForm, down_payment: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Tenure (Months)</label>
          <select value={calcForm.tenure_months} onChange={(e) => setCalcForm({ ...calcForm, tenure_months: e.target.value })} className="w-full border rounded-lg px-3 py-2 text-sm bg-white">
            <option value={24}>24 Months</option>
            <option value={36}>36 Months</option>
            <option value={48}>48 Months</option>
            <option value={60}>60 Months</option>
          </select>
        </div>
        <button type="submit" className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700">
          Calculate Estimate
        </button>
      </form>

      {calcResult && (
        <div className="p-4 bg-blue-50 border border-blue-200 rounded-xl text-sm flex flex-wrap justify-between items-center gap-3">
          <div>
            <strong>Estimated EMI:</strong> ₹{Number(calcResult.estimated_monthly_emi).toLocaleString('en-IN')}/month for {calcResult.tenure_months} months @ {calcResult.interest_rate_percent}%
            <div className="text-xs text-slate-600 mt-0.5">{calcResult.disclaimer}</div>
          </div>
          <div className="text-xs text-slate-700">Missing Docs: {calcResult.missing_documents.join(', ')}</div>
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Model</th>
              <th className="px-4 py-3">Loan Amount</th>
              <th className="px-4 py-3">Est. EMI</th>
              <th className="px-4 py-3">Missing Documents</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {enquiries.map((f) => (
              <tr key={f.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium text-slate-900">{f.customer_name}</td>
                <td className="px-4 py-3 text-slate-700">{f.vehicle_model}</td>
                <td className="px-4 py-3 text-slate-700">₹{Number(f.loan_amount).toLocaleString('en-IN')} ({f.tenure_months}m)</td>
                <td className="px-4 py-3 font-semibold text-blue-700">₹{Number(f.estimated_emi).toLocaleString('en-IN')}/mo</td>
                <td className="px-4 py-3 text-xs text-slate-600">{(f.missing_documents || []).join(', ')}</td>
                <td className="px-4 py-3"><Badge value={f.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
