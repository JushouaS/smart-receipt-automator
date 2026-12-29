const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function fetchJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${path} failed (${res.status}): ${detail}`);
  }
  return res.json();
}

export const api = {
  summary: () => fetchJson("/api/metrics/summary"),
  receipts: () => fetchJson("/api/receipts"),
  uploadReceipt: (file) => {
    const form = new FormData();
    form.append("file", file);
    return fetchJson("/api/receipts/upload", { method: "POST", body: form });
  },
  updateReceipt: (id, payload) =>
    fetchJson(`/api/receipts/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  resolveAlert: (id) => fetchJson(`/api/alerts/${id}/resolve`, { method: "POST" }),
};
