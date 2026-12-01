const API_URL = "http://127.0.0.1:8000";

export function getToken() {
  return localStorage.getItem("token") || sessionStorage.getItem("token");
}

export function saveToken(token, remember) {
  localStorage.removeItem("token");
  sessionStorage.removeItem("token");
  (remember ? localStorage : sessionStorage).setItem("token", token);
}

export function clearToken() {
  localStorage.removeItem("token");
  sessionStorage.removeItem("token");
}

function readError(data) {
  if (!data || !data.detail) return "Something went wrong. Please try again.";
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((d) => String(d.msg).replace(/^Value error, /, ""))
      .join(" ");
  }
  return "Something went wrong. Please try again.";
}

export async function apiRequest(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  // For file uploads the browser must set the content type itself.
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // some responses (like delete) have no body
  }

  if (!response.ok) throw new Error(readError(data));
  return data;
}