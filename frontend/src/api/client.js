const API = import.meta.env.VITE_API_URL || "";

function authHeaders() {
  const token = localStorage.getItem("tt_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(path, options = {}) {
  const headers = { ...authHeaders(), ...(options.headers || {}) };
  if (options.json) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
    delete options.json;
  }
  const res = await fetch(`${API}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  login: (email, password) => {
    const body = new URLSearchParams();
    body.set("username", email);
    body.set("password", password);
    return request("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
  },
  me: () => request("/api/auth/me"),
  jobs: () => request("/api/jobs"),
  publicJobs: () => request("/api/jobs/public"),
  createJob: (data) => request("/api/jobs", { method: "POST", json: data }),
  updateJob: (id, data) => request(`/api/jobs/${id}`, { method: "PATCH", json: data }),
  candidates: () => request("/api/candidates"),
  updateCandidate: (id, data) =>
    request(`/api/candidates/${id}`, { method: "PATCH", json: data }),
  pipeline: (jobId) =>
    request(`/api/applications/pipeline${jobId ? `?job_id=${jobId}` : ""}`),
  setStage: (appId, stage) =>
    request(`/api/applications/${appId}/stage`, { method: "PATCH", json: { stage } }),
  rankJob: (jobId) => request(`/api/matching/rank/${jobId}`, { method: "POST" }),
  addNote: (appId, body) =>
    request(`/api/applications/${appId}/notes`, { method: "POST", json: { body } }),
  notes: (appId) => request(`/api/applications/${appId}/notes`),
  addScorecard: (appId, data) =>
    request(`/api/applications/${appId}/scorecards`, { method: "POST", json: data }),
  slots: (jobId) =>
    request(`/api/interviews/slots${jobId ? `?job_id=${jobId}` : ""}`),
  createSlot: (data) => request("/api/interviews/slots", { method: "POST", json: data }),
  bookingPreview: (token) =>
    request(`/api/interviews/booking/preview?token=${encodeURIComponent(token)}`),
  book: (token, email) =>
    request("/api/interviews/book", { method: "POST", json: { token, email } }),
  exportCandidate: (id) => request(`/api/gdpr/export/${id}`),
  eraseCandidate: (id) => request(`/api/gdpr/erase/${id}`, { method: "POST" }),
  apply: (formData) =>
    request("/api/candidates/apply", { method: "POST", body: formData }),
  parseCv: (formData) =>
    request("/api/candidates/parse-cv", { method: "POST", body: formData }),
};
