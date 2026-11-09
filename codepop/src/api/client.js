// The one place that talks HTTP. Screens call the functions in ./<module>.js (users, catalog, orders, ai), never fetch().
//
// Every backend error has the shape {"error": {"code", "message", "details"}}.
// It is turned into an ApiError so screens can show `error.message` to the user
// and branch on `error.code`.

import { API_URL, REQUEST_TIMEOUT_MS } from './config';

let authToken = null;
let onSessionEnded = null;

export function setAuthToken(token) {
  authToken = token;
}

// AuthContext registers a callback so an expired/revoked token signs the user out everywhere.
export function setSessionEndedHandler(handler) {
  onSessionEnded = handler;
}

export class ApiError extends Error {
  constructor(status, code, message, details = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const SESSION_CODES = ['token_invalid', 'token_revoked', 'token_not_valid', 'account_frozen', 'account_deleted'];

function buildUrl(path, query) {
  const params = Object.entries(query || {})
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(value)}`);
  return `${API_URL}${path}${params.length ? `?${params.join('&')}` : ''}`;
}

export async function request(method, path, { body, query, auth = true } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && authToken) headers.Authorization = `Bearer ${authToken}`;

  let response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    const timedOut = err && err.name === 'AbortError';
    throw new ApiError(
      0,
      timedOut ? 'timeout' : 'network_error',
      timedOut
        ? 'CodePop is taking too long to answer. Please try again.'
        : "Can't reach CodePop. Check your internet connection and try again.",
    );
  } finally {
    clearTimeout(timer);
  }

  if (response.status === 204) return null;
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const error = (data && data.error) || {};
    const apiError = new ApiError(
      response.status,
      error.code || 'error',
      error.message || 'Something went wrong. Please try again.',
      error.details || {},
    );
    if (response.status === 401 && authToken && SESSION_CODES.includes(apiError.code) && onSessionEnded) {
      onSessionEnded(apiError);
    }
    throw apiError;
  }
  return data;
}

export const api = {
  get: (path, query, opts) => request('GET', path, { ...opts, query }),
  post: (path, body, opts) => request('POST', path, { ...opts, body: body ?? {} }),
  put: (path, body, opts) => request('PUT', path, { ...opts, body }),
  patch: (path, body, opts) => request('PATCH', path, { ...opts, body }),
  delete: (path, opts) => request('DELETE', path, opts),
};
