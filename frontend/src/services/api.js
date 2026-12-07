// Single place where the frontend talks to the backend.
// The base URL comes from VITE_API_BASE_URL (see frontend/.env.example) and
// falls back to the local Flask server. Never hardcode it anywhere else.
const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  // Legacy variable name, kept so older local .env files keep working.
  import.meta.env.VITE_API_URL ||
  "http://localhost:5000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  constructor(message, code, status) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function request(path, options) {
  let response;

  try {
    response = await fetch(`${API_BASE}${path}`, options);
  } catch {
    // fetch only rejects when the request never reached the server.
    throw new ApiError(
      "Cannot connect to server. Check if the backend is running.",
      "NETWORK_ERROR",
      0
    );
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || !payload || payload.success !== true) {
    throw new ApiError(
      payload?.error || "Request failed. Please try again.",
      payload?.code || "REQUEST_FAILED",
      response.status
    );
  }

  return payload;
}

export function apiGet(path) {
  return request(path);
}

export function apiPost(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
}

export function apiPatch(path, body) {
  return request(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
}

export { API_BASE };
