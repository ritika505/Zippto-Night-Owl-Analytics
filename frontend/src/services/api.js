/** Read-only API service connecting React frontend to FastAPI + DuckDB backend. */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

function buildQuery(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== '' && v !== 'All' && v !== 'all') {
      sp.set(k, String(v));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  let res;
  try {
    res = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
    });
  } catch (err) {
    const target = API_BASE || window.location.origin;
    const isLocal = /localhost|127\.0\.0\.1/.test(target);
    throw new Error(
      isLocal
        ? `Unable to reach analytics API at ${target}. Start FastAPI locally with: python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload`
        : `Unable to reach analytics API at ${target}. Check that VITE_API_BASE_URL is set correctly, Render is awake (free tier takes ~30-60s), and CORS_ALLOWED_ORIGINS on Render includes ${window.location.origin}.`
    );
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const json = await res.json();
      if (json.detail) detail = json.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getMeta: () => request('/api/meta'),
  getOverview: (filters) => request(`/api/overview${buildQuery(filters)}`),
  getBusinessPerformance: (filters) =>
    request(`/api/business-performance${buildQuery(filters)}`),
  getUnitEconomics: (filters) =>
    request(`/api/unit-economics${buildQuery(filters)}`),
  getExperiment: (filters) =>
    request(`/api/experiment${buildQuery({ city: filters.city })}`),
  getCustomerInsights: (filters) =>
    request(
      `/api/customer-insights${buildQuery({
        city: filters.city,
        experiment_group: filters.experiment_group,
      })}`
    ),
  getDataQuality: () => request('/api/data-quality'),
  getForecast: () => request('/api/forecast'),
  askData: (question, sessionId = null, history = []) =>
    request('/api/ask', {
      method: 'POST',
      body: JSON.stringify({
        question,
        session_id: sessionId || undefined,
        history: Array.isArray(history) && history.length > 0 ? history.slice(-8) : undefined,
      }),
    }),
};
