const $ = id => document.getElementById(id);

const store = {
  get: k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
  set: (k, v) => localStorage.setItem(k, JSON.stringify(v)),
  del: k => localStorage.removeItem(k)
};

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[c]));

function toast(msg, isErr = false) {
  const container = $('toasts');
  if (!container) return;
  const el = document.createElement('div');
  el.className = 'toast' + (isErr ? ' err' : '');
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

function guardAuth(requiredRole) {
  const token = store.get('token');
  const role = store.get('role');
  if (!token || (requiredRole && role !== requiredRole)) {
    localStorage.clear();
    window.location.replace('/');
  }
}

async function api(path, method = 'GET', body = null, silent = false) {
  const token = store.get('token');
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;

  try {
    const res = await fetch(path, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined
    });
    const data = await res.json().catch(() => ({}));

    if (res.status === 401) {
      localStorage.clear();
      window.location.replace('/');
      return { ok: false, status: 401, data };
    }

    if (!res.ok) {
      toast(data.error || data.message || `Error (${res.status})`, true);
      return { ok: false, status: res.status, data };
    }

    if (!silent && data.message) toast(data.message);
    return { ok: true, status: res.status, data };
  } catch {
    toast('Cannot connect to Rent-A-Ride server.', true);
    return { ok: false, status: 0, data: {} };
  }
}