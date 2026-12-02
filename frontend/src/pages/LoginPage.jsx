import { useState } from 'react';
import { Lock, ShieldCheck, UserCheck, Zap } from 'lucide-react';
import { api, setAuthToken } from '../services/api';

export function LoginPage({ onLogin }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submitLogin = async (u, p) => {
    setError('');
    setLoading(true);
    try {
      const res = await api.login(u, p);
      setAuthToken(res.access_token);
      onLogin(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    submitLogin(username, password);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl p-8 space-y-6 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-blue-600 text-white flex items-center justify-center">
            <Zap className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-900">EV Sales Intelligence</h1>
            <p className="text-xs text-slate-500">Admin & Employee Portal Sign In</p>
          </div>
        </div>

        {error && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg">{error}</div>}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Username</label>
            <input
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter admin or employee username"
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50"
          >
            <Lock className="w-4 h-4" /> {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="pt-4 border-t border-slate-200 space-y-2.5">
          <div className="text-xs font-medium text-slate-500 uppercase">Demo Credentials (Quick Sign-In)</div>
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => submitLogin('admin', 'admin123')}
              className="p-2.5 border border-slate-200 rounded-lg text-left hover:border-blue-400 hover:bg-blue-50/40"
            >
              <div className="flex items-center gap-1.5 text-xs font-semibold text-blue-700">
                <ShieldCheck className="w-3.5 h-3.5" /> Admin Login
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">admin / admin123</div>
            </button>
            <button
              type="button"
              onClick={() => submitLogin('employee', 'emp123')}
              className="p-2.5 border border-slate-200 rounded-lg text-left hover:border-emerald-400 hover:bg-emerald-50/40"
            >
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                <UserCheck className="w-3.5 h-3.5" /> Employee Login
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">employee / emp123</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
