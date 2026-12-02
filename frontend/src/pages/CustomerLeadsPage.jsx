import { useEffect, useRef, useState } from 'react';
import { Download, FileSpreadsheet, Plus, Search, X } from 'lucide-react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

const EMPTY_FORM = {
  sl_no: '',
  external_lead_id: '',
  full_name: '',
  phone: '',
  email: '',
  state: '',
  city: '',
  focused_city: '',
  pin_code: '',
  dealer: '',
  assigned_to: '',
  lead_source: 'Website',
  lead_stage: 'NEW',
  preferred_model: 'Ather 450X',
  vehicle_quantity: 1,
  lead_managers: '',
  lead_status: 'Open',
  budget: '',
  purchase_timeline: '15 days',
  followup_required: false,
  next_followup_date: '',
  followup_next_status: '',
  test_ride_required: false,
  demo_scheduled_date: '',
  demo_status1: '',
  demo_status2: '',
  financing_required: false,
  finance_status1: '',
  finance_status2: '',
  finance_status3: '',
  exchange_needed: false,
  exchange_status1: '',
  sales_closure: '',
  sales_closure_status1: '',
  not_interested_next_status: '',
  not_connected_next_status: '',
  blocker_reason: '',
  interest_notes: '',
  lead_created_str: '',
  lead_created_month: '',
  last_modified_str: '',
  last_modified_by: '',
};

export function CustomerLeadsPage({ onSelectForAgent }) {
  const [customers, setCustomers] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [search, setSearch] = useState('');
  const [priority, setPriority] = useState('ALL');
  const [stage, setStage] = useState('ALL');
  const [selected, setSelected] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [addingVehicle, setAddingVehicle] = useState(false);
  const [newVeh, setNewVeh] = useState({ model_name: '', variant: 'Standard', ex_showroom_price: '' });
  const [importMsg, setImportMsg] = useState('');
  const fileRef = useRef(null);

  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState('');

  const load = () => {
    api.listCustomers({ search, priority, stage }).then(setCustomers).catch((e) => setError(e.message));
    api.listVehicles().then((v) => {
      setVehicles(v);
      if (v.length > 0 && !form.preferred_model) {
        setForm((f) => ({ ...f, preferred_model: v[0].model_name }));
      }
    });
  };

  useEffect(() => {
    load();
  }, [priority, stage]);

  const handleAddInlineVehicle = async () => {
    if (!newVeh.model_name.trim() || !newVeh.ex_showroom_price) return;
    setError('');
    try {
      const created = await api.createVehicle({
        model_name: newVeh.model_name.trim(),
        variant: newVeh.variant.trim() || 'Standard',
        ex_showroom_price: Number(newVeh.ex_showroom_price),
      });
      await api.listVehicles().then(setVehicles);
      setForm((f) => ({ ...f, preferred_model: created.model_name }));
      setNewVeh({ model_name: '', variant: 'Standard', ex_showroom_price: '' });
      setAddingVehicle(false);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await api.createCustomer({
        ...form,
        sl_no: form.sl_no ? Number(form.sl_no) : null,
        vehicle_quantity: form.vehicle_quantity ? Number(form.vehicle_quantity) : 1,
        budget: form.budget ? Number(form.budget) : null,
      });
      setShowCreate(false);
      setForm({ ...EMPTY_FORM, preferred_model: vehicles[0]?.model_name || 'Ather 450X' });
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleExcelImport = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setImportMsg('');
    try {
      const res = await api.importLeadsExcel(file);
      setImportMsg(`Excel/CSV Import complete: ${res.inserted} inserted, ${res.skipped_duplicates} duplicates skipped.`);
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const openDetail = async (id) => {
    const detail = await api.getCustomer(id);
    setSelected(detail);
  };

  const fInput = (label, key, type = 'text', placeholder = '') => (
    <div>
      <label className="block text-[11px] font-medium text-slate-600 mb-0.5">{label}</label>
      <input
        type={type}
        placeholder={placeholder || label}
        value={form[key] ?? ''}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        className="w-full border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs"
      />
    </div>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Customer Lead Management</h1>
          <p className="text-sm text-slate-500">Punch 40-column dealership leads, add new company EVs inline, or bulk import Excel/CSV.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={api.importTemplateUrl}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-200 bg-white text-slate-700 text-xs font-medium rounded-lg hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" /> 40-Col Template
          </a>
          <label className="inline-flex items-center gap-1.5 px-3 py-2 border border-emerald-600 text-emerald-700 bg-white text-xs font-medium rounded-lg hover:bg-emerald-50 cursor-pointer">
            <FileSpreadsheet className="w-3.5 h-3.5" /> Import Excel / CSV
            <input ref={fileRef} type="file" accept=".xlsx,.csv" onChange={handleExcelImport} className="hidden" />
          </label>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700"
          >
            <Plus className="w-4 h-4" /> New Customer Lead
          </button>
        </div>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg">{error}</div>}
      {importMsg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-lg">{importMsg}</div>}

      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
            placeholder="Search name, mobile, code, or model_info..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:border-blue-500"
          />
        </div>
        <select value={priority} onChange={(e) => setPriority(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="ALL">All Priorities</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>
        <select value={stage} onChange={(e) => setStage(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="ALL">All Stages</option>
          <option value="NEW">NEW</option>
          <option value="CONTACTED">CONTACTED</option>
          <option value="QUALIFIED">QUALIFIED</option>
          <option value="TEST_RIDE">TEST_RIDE</option>
          <option value="FINANCE">FINANCE</option>
          <option value="CLOSED_WON">CLOSED_WON</option>
          <option value="DO_NOT_CONTACT">DO_NOT_CONTACT</option>
        </select>
        <button onClick={load} className="px-4 py-2 text-sm font-medium bg-slate-900 text-white rounded-lg hover:bg-slate-800">
          Search
        </button>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">ID / Sl</th>
              <th className="px-4 py-3">Name & Mobile</th>
              <th className="px-4 py-3">City / Dealer</th>
              <th className="px-4 py-3">model_info (Qty)</th>
              <th className="px-4 py-3">Assigned To</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3">Stage</th>
              <th className="px-4 py-3">Consent</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {customers.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono text-xs text-slate-600">
                  <div>{c.external_lead_id || c.customer_code}</div>
                  {c.sl_no && <div className="text-[10px] text-slate-400">Sl #{c.sl_no}</div>}
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-900">{c.full_name}</div>
                  <div className="text-xs text-slate-500">{c.phone}</div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-700">
                  <div>{c.city || c.state || '—'}</div>
                  <div className="text-slate-400">{c.dealer || ''}</div>
                </td>
                <td className="px-4 py-3 text-slate-700">
                  {c.preferred_model || '—'} {c.vehicle_quantity ? `(${c.vehicle_quantity})` : ''}
                </td>
                <td className="px-4 py-3 text-xs text-slate-700">{c.assigned_to || '—'}</td>
                <td className="px-4 py-3"><Badge value={c.lead_priority} /></td>
                <td className="px-4 py-3"><Badge value={c.lead_stage} /></td>
                <td className="px-4 py-3"><Badge value={c.consent_status} /></td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openDetail(c.id)} className="text-blue-600 hover:underline text-xs font-medium">View</button>
                  {onSelectForAgent && (
                    <button onClick={() => onSelectForAgent(c.id)} className="text-slate-700 hover:text-blue-600 text-xs font-medium">
                      Analyse
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-3xl w-full max-h-[88vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">{selected.full_name} ({selected.external_lead_id || selected.customer_code})</h2>
                <p className="text-xs text-slate-500">{selected.phone} · {selected.email || 'No email'} · Source: {selected.lead_source}</p>
              </div>
              <button onClick={() => setSelected(null)} className="p-1 text-slate-400 hover:text-slate-700"><X className="w-5 h-5" /></button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2.5 text-xs">
              <div><strong>Sl No:</strong> {selected.sl_no ?? '—'}</div>
              <div><strong>State / City:</strong> {selected.state || '—'} / {selected.city || '—'}</div>
              <div><strong>Focused City / PIN:</strong> {selected.focused_city || '—'} / {selected.pin_code || '—'}</div>
              <div><strong>Dealer:</strong> {selected.dealer || '—'}</div>
              <div><strong>Assigned To:</strong> {selected.assigned_to || '—'}</div>
              <div><strong>Lead Managers:</strong> {selected.lead_managers || '—'}</div>
              <div><strong>model_info (Qty):</strong> {selected.preferred_model || '—'} ({selected.vehicle_quantity || 1})</div>
              <div><strong>Status:</strong> {selected.lead_status || '—'}</div>
              <div><strong>Follow Up:</strong> {selected.followup_required ? 'Yes' : 'No'} ({selected.next_followup_date || '—'})</div>
              <div><strong>Follow Up/Next Status:</strong> {selected.followup_next_status || '—'}</div>
              <div><strong>Demo Scheduled:</strong> {selected.demo_scheduled_date || '—'} ({selected.demo_status1 || '—'} / {selected.demo_status2 || '—'})</div>
              <div><strong>Finance Status:</strong> {selected.finance_status1 || '—'} / {selected.finance_status2 || '—'} / {selected.finance_status3 || '—'}</div>
              <div><strong>Exchange:</strong> {selected.exchange_needed ? 'Yes' : 'No'} ({selected.exchange_status1 || '—'})</div>
              <div><strong>Sales Closure:</strong> {selected.sales_closure || '—'} ({selected.sales_closure_status1 || '—'})</div>
              <div><strong>Not Interested / Connected:</strong> {selected.not_interested_next_status || '—'} / {selected.not_connected_next_status || '—'}</div>
              <div><strong>Blocker Reason:</strong> {selected.blocker_reason || '—'}</div>
              <div><strong>Lead Created / Month:</strong> {selected.lead_created_str || '—'} ({selected.lead_created_month || '—'})</div>
              <div><strong>Last Modified:</strong> {selected.last_modified_str || '—'} by {selected.last_modified_by || '—'}</div>
            </div>
            {selected.interest_notes && (
              <div className="p-3 bg-slate-50 border rounded-lg text-xs"><strong>Comments Or Remarks:</strong> {selected.interest_notes}</div>
            )}
            <div>
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Interaction History</h3>
              <div className="space-y-2">
                {selected.interactions?.length ? (
                  selected.interactions.map((i) => (
                    <div key={i.id} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs">
                      <div className="flex justify-between font-medium text-slate-700">
                        <span>{i.channel} ({i.direction})</span>
                        <span>{i.created_by}</span>
                      </div>
                      <p className="text-slate-600 mt-1">{i.summary}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500">No interactions logged yet.</p>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <form onSubmit={handleCreate} className="bg-white rounded-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-4">
            <div className="flex justify-between items-center border-b pb-2">
              <h2 className="text-base font-semibold">Punch New Customer Lead (40-Column Compatible)</h2>
              <button type="button" onClick={() => setShowCreate(false)}><X className="w-5 h-5 text-slate-400" /></button>
            </div>

            <div className="text-xs font-semibold text-blue-700 uppercase">1. Identity, Location & Dealer</div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
              {fInput('sl no', 'sl_no', 'number')}
              {fInput('id (External)', 'external_lead_id')}
              <div>
                <label className="block text-[11px] font-medium text-slate-600 mb-0.5">Name *</label>
                <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs" />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-600 mb-0.5">Mobile *</label>
                <input required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="w-full border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs" />
              </div>
              {fInput('Email', 'email', 'email')}
              {fInput('State', 'state')}
              {fInput('City', 'city')}
              {fInput('Focused City', 'focused_city')}
              {fInput('pin_code', 'pin_code')}
              {fInput('Dealer', 'dealer')}
              {fInput('Assigned To', 'assigned_to')}
              {fInput('Lead Managers', 'lead_managers')}
            </div>

            <div className="text-xs font-semibold text-blue-700 uppercase pt-2">2. Vehicle (model_info), Source & Stage</div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5 items-end">
              <div className="col-span-2">
                <div className="flex items-center justify-between mb-0.5">
                  <label className="text-[11px] font-medium text-slate-600">model_info (Company EV)</label>
                  <button type="button" onClick={() => setAddingVehicle((v) => !v)} className="text-[11px] text-blue-600 hover:underline font-medium">
                    {addingVehicle ? 'Cancel' : '+ Add New Company EV'}
                  </button>
                </div>
                {!addingVehicle ? (
                  <select value={form.preferred_model} onChange={(e) => setForm({ ...form, preferred_model: e.target.value })} className="w-full border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs bg-white">
                    {vehicles.map((v) => (
                      <option key={v.id} value={v.model_name}>{v.model_name} (₹{Number(v.ex_showroom_price).toLocaleString('en-IN')})</option>
                    ))}
                  </select>
                ) : (
                  <div className="p-2 bg-slate-50 border rounded-lg flex gap-1.5">
                    <input placeholder="New Model" value={newVeh.model_name} onChange={(e) => setNewVeh({ ...newVeh, model_name: e.target.value })} className="border rounded px-2 py-1 text-xs flex-1 bg-white" />
                    <input type="number" placeholder="Price" value={newVeh.ex_showroom_price} onChange={(e) => setNewVeh({ ...newVeh, ex_showroom_price: e.target.value })} className="border rounded px-2 py-1 text-xs w-24 bg-white" />
                    <button type="button" onClick={handleAddInlineVehicle} className="px-2.5 py-1 bg-slate-900 text-white text-xs rounded">Save</button>
                  </div>
                )}
              </div>
              {fInput('Vehicle Quantity', 'vehicle_quantity', 'number')}
              {fInput('Lead Source', 'lead_source')}
              {fInput('Lead Stage', 'lead_stage')}
              {fInput('Status', 'lead_status')}
              {fInput('Budget (₹)', 'budget', 'number')}
              {fInput('Purchase Timeline', 'purchase_timeline')}
            </div>

            <div className="text-xs font-semibold text-blue-700 uppercase pt-2">3. Follow-Up, Demo, Finance & Exchange</div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
              <label className="flex items-center gap-2 text-xs pt-4">
                <input type="checkbox" checked={form.followup_required} onChange={(e) => setForm({ ...form, followup_required: e.target.checked })} />
                Follow Up Required
              </label>
              {fInput('Follow Up Date', 'next_followup_date', 'date')}
              {fInput('Follow Up/Next Status', 'followup_next_status')}
              <label className="flex items-center gap-2 text-xs pt-4">
                <input type="checkbox" checked={form.test_ride_required} onChange={(e) => setForm({ ...form, test_ride_required: e.target.checked })} />
                Demo Required
              </label>
              {fInput('Demo Scheduled Date', 'demo_scheduled_date', 'date')}
              {fInput('Demo_Status1', 'demo_status1')}
              {fInput('Demo_Status2', 'demo_status2')}
              <label className="flex items-center gap-2 text-xs pt-4">
                <input type="checkbox" checked={form.financing_required} onChange={(e) => setForm({ ...form, financing_required: e.target.checked })} />
                Finance Required
              </label>
              {fInput('Finance_Status1', 'finance_status1')}
              {fInput('Finance_Status2', 'finance_status2')}
              {fInput('Finance_Status3', 'finance_status3')}
              <label className="flex items-center gap-2 text-xs pt-4">
                <input type="checkbox" checked={form.exchange_needed} onChange={(e) => setForm({ ...form, exchange_needed: e.target.checked })} />
                Exchange Needed
              </label>
              {fInput('Exchange_Status1', 'exchange_status1')}
            </div>

            <div className="text-xs font-semibold text-blue-700 uppercase pt-2">4. Closure, Outcomes & Audit</div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
              {fInput('Sales Closure', 'sales_closure')}
              {fInput('Sales_Closure_Status1', 'sales_closure_status1')}
              {fInput('Not Interested Next Status', 'not_interested_next_status')}
              {fInput('Not Connected Next Status', 'not_connected_next_status')}
              {fInput('Blocker Reason', 'blocker_reason')}
              {fInput('Lead Created', 'lead_created_str')}
              {fInput('Lead Created Month', 'lead_created_month')}
              {fInput('Last Modified', 'last_modified_str')}
              {fInput('Last Modified by', 'last_modified_by')}
              <div className="col-span-2 md:col-span-3">
                <label className="block text-[11px] font-medium text-slate-600 mb-0.5">Comments Or Remarks</label>
                <input value={form.interest_notes} onChange={(e) => setForm({ ...form, interest_notes: e.target.value })} className="w-full border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs" />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 text-sm border rounded-lg">Cancel</button>
              <button type="submit" className="px-4 py-2 text-sm bg-blue-600 text-white rounded-lg">Save 40-Col Lead</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
