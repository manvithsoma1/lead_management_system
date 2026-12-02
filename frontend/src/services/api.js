const API_BASE = import.meta.env.VITE_API_BASE || '/api';

export function getAuthToken() {
  return localStorage.getItem('ev_sales_token') || '';
}

export function setAuthToken(token) {
  if (token) localStorage.setItem('ev_sales_token', token);
  else localStorage.removeItem('ev_sales_token');
}

async function request(path, options = {}) {
  const token = getAuthToken();
  const headers = {
    ...(options.isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  login: (username, password) =>
    request('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  me: () => request('/auth/me'),
  listUsers: () => request('/admin/users'),
  createUser: (payload) => request('/admin/users', { method: 'POST', body: JSON.stringify(payload) }),
  toggleUser: (id) => request(`/admin/users/${id}/toggle`, { method: 'PATCH' }),

  health: () => request('/health'),
  getDashboard: () => request('/dashboard'),
  listCustomers: (params = {}) => {
    const q = new URLSearchParams();
    if (params.search) q.set('search', params.search);
    if (params.priority && params.priority !== 'ALL') q.set('priority', params.priority);
    if (params.stage && params.stage !== 'ALL') q.set('stage', params.stage);
    const qs = q.toString();
    return request(`/customers${qs ? `?${qs}` : ''}`);
  },
  getCustomer: (id) => request(`/customers/${id}`),
  createCustomer: (payload) => request('/customers', { method: 'POST', body: JSON.stringify(payload) }),
  updateCustomer: (id, payload) => request(`/customers/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),

  importTemplateUrl: `${API_BASE}/leads/import-template`,
  importLeadsExcel: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/leads/import-excel', { method: 'POST', body: fd, isFormData: true });
  },

  getAgentStatus: () => request('/agent/status'),
  analyzeCustomer: (customer_id, enquiry_text = '') =>
    request('/agent/analyze', { method: 'POST', body: JSON.stringify({ customer_id, enquiry_text }) }),
  pauseAgent: () => request('/agent/pause', { method: 'POST' }),
  resumeAgent: () => request('/agent/resume', { method: 'POST' }),
  getScenarios: () => request('/agent/scenarios'),
  getAgentLogs: (limit = 30) => request(`/agent/logs?limit=${limit}`),

  listApprovals: () => request('/approvals'),
  approveAction: (id, reviewed_by = 'Sales Manager') =>
    request(`/approvals/${id}/approve`, { method: 'POST', body: JSON.stringify({ reviewed_by }) }),
  rejectAction: (id, reviewed_by = 'Sales Manager') =>
    request(`/approvals/${id}/reject`, { method: 'POST', body: JSON.stringify({ reviewed_by }) }),

  voiceTurn: (payload) => request('/voice/turn', { method: 'POST', body: JSON.stringify(payload) }),
  voiceComplete: (payload) => request('/voice/complete', { method: 'POST', body: JSON.stringify(payload) }),
  listVoiceSummaries: () => request('/voice/summaries'),

  getCallingConfig: () => request('/calling/config'),
  listOutboundCalls: () => request('/calling/calls'),
  initiateOutboundCall: (payload) => request('/calling/initiate', { method: 'POST', body: JSON.stringify(payload) }),
  simulateCallComplete: (providerCallId, payload = {}) =>
    request(`/calling/simulate-complete/${providerCallId}`, { method: 'POST', body: JSON.stringify(payload) }),

  listFollowups: () => request('/followups'),
  createFollowup: (payload) => request('/followups', { method: 'POST', body: JSON.stringify(payload) }),
  updateFollowup: (id, payload) => request(`/followups/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  listVehicles: () => request('/vehicles'),
  createVehicle: (payload) => request('/vehicles', { method: 'POST', body: JSON.stringify(payload) }),
  listTestRides: () => request('/test-rides'),
  createTestRide: (payload) => request('/test-rides', { method: 'POST', body: JSON.stringify(payload) }),
  updateTestRide: (id, payload) => request(`/test-rides/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  listFinance: () => request('/finance'),
  calculateFinance: (payload) => request('/finance/calculate', { method: 'POST', body: JSON.stringify(payload) }),

  getSettings: () => request('/settings'),
  updateSettings: (payload) => request('/settings', { method: 'PUT', body: JSON.stringify(payload) }),
  reseed: () => request('/seed', { method: 'POST' }),
};
