const API_BASE = "/api/v1";

export async function apiRequest(path, { method = "GET", body = null, token = null, isFormData = false } = {}) {
  const headers = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (body && !isFormData) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? (isFormData ? body : JSON.stringify(body)) : null,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const code = data.error_code ? `[${data.error_code}] ` : "";
    throw new Error(`${code}${data.detail || "Request failed"}`);
  }
  return data;
}