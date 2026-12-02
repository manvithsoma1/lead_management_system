import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Badge } from '../components/Badge';

export function TestRidesPage() {
  const [vehicles, setVehicles] = useState([]);
  const [bookings, setBookings] = useState([]);

  const load = () => {
    api.listVehicles().then(setVehicles);
    api.listTestRides().then(setBookings);
  };

  useEffect(() => {
    load();
  }, []);

  const updateBooking = async (id, status) => {
    await api.updateTestRide(id, { status });
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Test-Ride Coordination & Demo Fleet</h1>
        <p className="text-sm text-slate-500">Live demo vehicle availability, time slots, and booking requests.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {vehicles.map((v) => (
          <div key={v.id} className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
            <div className="flex justify-between items-start">
              <div>
                <div className="font-semibold text-slate-900 text-sm">{v.model_name}</div>
                <div className="text-xs text-slate-500">{v.variant} · ₹{Number(v.ex_showroom_price).toLocaleString('en-IN')}</div>
              </div>
              <span className="text-xs text-blue-700 bg-blue-50 px-2 py-0.5 rounded">{v.range_km} km</span>
            </div>
            <div className="space-y-1 pt-2 border-t border-slate-100">
              {v.demo_units.map((u) => (
                <div key={u.code} className="flex items-center justify-between text-xs">
                  <span className="text-slate-600">{u.code} ({u.color})</span>
                  <Badge value={u.status} />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Vehicle Model</th>
              <th className="px-4 py-3">Date & Time</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Notes</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {bookings.map((b) => (
              <tr key={b.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium text-slate-900">{b.customer_name}</td>
                <td className="px-4 py-3 text-slate-700">{b.vehicle_model}</td>
                <td className="px-4 py-3 text-slate-700">{b.booking_date} · {b.booking_time}</td>
                <td className="px-4 py-3"><Badge value={b.status} /></td>
                <td className="px-4 py-3 text-xs text-slate-600">{b.notes}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  {b.status === 'REQUESTED' && (
                    <button onClick={() => updateBooking(b.id, 'CONFIRMED')} className="text-xs font-medium text-blue-600 hover:underline">
                      Confirm
                    </button>
                  )}
                  {b.status === 'CONFIRMED' && (
                    <button onClick={() => updateBooking(b.id, 'COMPLETED')} className="text-xs font-medium text-emerald-600 hover:underline">
                      Complete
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
