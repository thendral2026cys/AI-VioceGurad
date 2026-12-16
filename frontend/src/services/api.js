const API_BASE = '/api';
const TOKEN_KEY = 'vg_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (res.status === 401 && path !== '/auth/login' && path !== '/auth/register') {
    setStoredToken(null);
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      detail = errData.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    return res.json();
  }
  return res;
}

export const api = {
  // Auth & Preferences
  register: (payload) => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  me: () => request('/auth/me'),
  getPreferences: () => request('/auth/preferences'),
  updatePreferences: (payload) => request('/auth/preferences', { method: 'PUT', body: JSON.stringify(payload) }),

  // Detection with real upload progress
  uploadAudio: (file, retainAudio, onProgress) =>
    new Promise((resolve, reject) => {
      const formData = new FormData();
      formData.append('file', file);
      if (retainAudio !== null && retainAudio !== undefined) {
        formData.append('retain_audio', String(retainAudio));
      }

      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE}/detection/upload`);
      const token = getStoredToken();
      if (token) {
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
      }
      xhr.withCredentials = true;

      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };

      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText || '{}');
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data);
          } else {
            reject(new Error(data.detail || `Upload failed (${xhr.status})`));
          }
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      };

      xhr.onerror = () => reject(new Error('Network error while uploading audio.'));
      xhr.send(formData);
    }),

  getDetection: (id) => request(`/detection/${id}`),
  fetchRetainedAudioUrl: async (id) => {
    const res = await request(`/detection/${id}/audio`);
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },

  // History & Reports
  getHistory: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    return request(`/history?${qs.toString()}`);
  },
  deleteHistory: (id) => request(`/history/${id}`, { method: 'DELETE' }),
  exportReport: async (id, format = 'json') => {
    const res = await request(`/reports/${id}/export?format=${format}`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `voiceguard_report_${id.slice(0, 8)}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Dashboard
  getDashboardStats: () => request('/dashboard/statistics'),

  // Threat Intelligence
  getThreatMatches: () => request('/threat-intel/matches'),
  checkHash: (sha256_hash) => request('/threat-intel/check-hash', { method: 'POST', body: JSON.stringify({ sha256_hash }) }),

  // Prevention Centre
  getAlerts: () => request('/prevention/alerts'),
  submitIncident: (payload) => request('/prevention/incidents', { method: 'POST', body: JSON.stringify(payload) }),
  updateAlert: (id, payload) => request(`/prevention/alerts/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  getPlaybooks: () => request('/prevention/playbooks'),

  // Admin
  adminOverview: () => request('/admin/overview'),
  adminHealth: () => request('/admin/health'),
  adminUsers: () => request('/admin/users'),
  adminUpdateUser: (id, payload) => request(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  adminIncidents: () => request('/admin/incidents'),
  adminAuditLogs: (action = '') => request(`/admin/audit-logs${action ? `?action=${encodeURIComponent(action)}` : ''}`),
  adminModels: () => request('/admin/models'),
  adminActivateModel: (id) => request(`/admin/models/${id}/activate`, { method: 'POST' }),
  adminGetPolicy: () => request('/admin/retention-policy'),
  adminUpdatePolicy: (payload) => request('/admin/retention-policy', { method: 'PUT', body: JSON.stringify(payload) }),
};
