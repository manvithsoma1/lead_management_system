import { useEffect, useState } from 'react';
import { Car, Download, FileSpreadsheet, Plus, ShieldCheck, UserPlus } from 'lucide-react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function AdminPanelPage() {
  const [users, setUsers] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [userForm, setUserForm] = useState({ username: '', password: '', full_name: '', role: 'EMPLOYEE', designation: 'EV Sales Advisor' });
  const [vehForm, setVehForm] = useState({ model_name: '', variant: 'Standard', category: 'Electric Scooter', ex_showroom_price: '', range_km: 140, battery_kwh: 3.7, demo_available: true });
  const [importResult, setImportResult] = useState(null);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = () => {
    api.listUsers().then(setUsers).catch((e) => setError(e.message));
    api.listVehicles().then(setVehicles).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError('');
    setMsg('');
    try {
      await api.createUser(userForm);
      setUserForm({ username: '', password: '', full_name: '', role: 'EMPLOYEE', designation: 'EV Sales Advisor' });
      setMsg('New staff account created.');
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleToggleUser = async (id) => {
    await api.toggleUser(id);
    load();
  };

  const handleCreateVehicle = async (e) => {
    e.preventDefault();
    setError('');
    setMsg('');
    try {
      await api.createVehicle({
        ...vehForm,
        ex_showroom_price: Number(vehForm.ex_showroom_price),
        range_km: Number(vehForm.range_km),
        battery_kwh: Number(vehForm.battery_kwh),
      });
      setVehForm({ model_name: '', variant: 'Standard', category: 'Electric Scooter', ex_showroom_price: '', range_km: 140, battery_kwh: 3.7, demo_available: true });
      setMsg('New company EV vehicle added to catalog and demo inventory.');
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleExcelUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const res = await api.importLeadsExcel(file);
      setImportResult(res);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2.5">
        <ShieldCheck className="w-6 h-6 text-blue-600" />
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Admin Panel</h1>
          <p className="text-sm text-slate-500">Manage employee logins, company EV catalog, and bulk Excel lead imports.</p>
        </div>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg">{error}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm rounded-lg">{msg}</div>}

      {/* Bulk Excel Lead Import */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Bulk Excel / CSV Lead Punching
          </div>
          <a
            href={api.importTemplateUrl}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-slate-200 rounded-lg hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" /> Download Excel Template (.xlsx)
          </a>
        </div>
        <p className="text-xs text-slate-500">
          Upload an `.xlsx` or `.csv` file with columns: `full_name, phone, email, lead_source, preferred_model, budget, purchase_timeline, financing_required, test_ride_required, interest_notes`.
        </p>
        <input type="file" accept=".xlsx,.csv" onChange={handleExcelUpload} className="text-sm" />
        {importResult && (
          <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-900">
            Imported <strong>{importResult.inserted}</strong> leads · Skipped duplicates: <strong>{importResult.skipped_duplicates}</strong>
            {importResult.errors?.length > 0 && <div className="text-red-700 mt-1">Errors: {importResult.errors.join(' | ')}</div>}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Staff / Employee Accounts */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <UserPlus className="w-4 h-4 text-blue-600" /> Staff & Employee Accounts
          </div>
          <form onSubmit={handleCreateUser} className="grid grid-cols-2 gap-2.5 text-sm">
            <input required placeholder="Full Name" value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} className="border rounded-lg px-3 py-2" />
            <input required placeholder="Username" value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} className="border rounded-lg px-3 py-2" />
            <input required type="password" placeholder="Password" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} className="border rounded-lg px-3 py-2" />
            <select value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value })} className="border rounded-lg px-3 py-2 bg-white">
              <option value="EMPLOYEE">EMPLOYEE</option>
              <option value="ADMIN">ADMIN</option>
            </select>
            <input placeholder="Designation" value={userForm.designation} onChange={(e) => setUserForm({ ...userForm, designation: e.target.value })} className="border rounded-lg px-3 py-2 col-span-2" />
            <button type="submit" className="col-span-2 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700">
              Create Staff Account
            </button>
          </form>
          <div className="divide-y divide-slate-100 border-t border-slate-100 pt-2">
            {users.map((u) => (
              <div key={u.id} className="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-slate-900">{u.full_name} ({u.username})</div>
                  <div className="text-slate-500">{u.designation}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge value={u.role} />
                  <button onClick={() => handleToggleUser(u.id)} className="text-blue-600 hover:underline">
                    {u.is_active ? 'Disable' : 'Enable'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Company EV Vehicles */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Car className="w-4 h-4 text-blue-600" /> Add Company EV Vehicle Model
          </div>
          <form onSubmit={handleCreateVehicle} className="grid grid-cols-2 gap-2.5 text-sm">
            <input required placeholder="Model Name (e.g. River Indie)" value={vehForm.model_name} onChange={(e) => setVehForm({ ...vehForm, model_name: e.target.value })} className="border rounded-lg px-3 py-2 col-span-2" />
            <input placeholder="Variant" value={vehForm.variant} onChange={(e) => setVehForm({ ...vehForm, variant: e.target.value })} className="border rounded-lg px-3 py-2" />
            <input required type="number" placeholder="Ex-Showroom Price (₹)" value={vehForm.ex_showroom_price} onChange={(e) => setVehForm({ ...vehForm, ex_showroom_price: e.target.value })} className="border rounded-lg px-3 py-2" />
            <input type="number" placeholder="Range (km)" value={vehForm.range_km} onChange={(e) => setVehForm({ ...vehForm, range_km: e.target.value })} className="border rounded-lg px-3 py-2" />
            <input type="number" step="0.1" placeholder="Battery (kWh)" value={vehForm.battery_kwh} onChange={(e) => setVehForm({ ...vehForm, battery_kwh: e.target.value })} className="border rounded-lg px-3 py-2" />
            <label className="col-span-2 flex items-center gap-2 text-xs text-slate-700">
              <input type="checkbox" checked={vehForm.demo_available} onChange={(e) => setVehForm({ ...vehForm, demo_available: e.target.checked })} />
              Demo unit available for test rides immediately
            </label>
            <button type="submit" className="col-span-2 py-2 bg-slate-900 text-white rounded-lg font-medium hover:bg-slate-800 inline-flex items-center justify-center gap-1.5">
              <Plus className="w-4 h-4" /> Add Company EV Vehicle
            </button>
          </form>
          <div className="divide-y divide-slate-100 border-t border-slate-100 pt-2 max-h-56 overflow-y-auto">
            {vehicles.map((v) => (
              <div key={v.id} className="py-2 flex justify-between text-xs">
                <span className="font-medium text-slate-900">{v.model_name} ({v.variant})</span>
                <span className="text-slate-600">₹{Number(v.ex_showroom_price).toLocaleString('en-IN')} · {v.range_km} km</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
