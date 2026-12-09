/**
 * HTTP layer shared by every service.
 *
 * VITE_USE_MOCK !== 'false'  -> local mocks (default; fallback when the backend is down).
 * VITE_USE_MOCK === 'false'  -> real backend at VITE_API_URL (cookies via credentials: 'include').
 * The auth token lives in an httpOnly cookie; it is NEVER read or stored by the frontend.
 */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false'
export const API_URL = ((import.meta.env.VITE_API_URL as string | undefined) ?? '/api').replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type Query = Record<string, string | number | boolean | undefined | null>

export function buildQuery(params?: object): string {
  if (!params) return ''
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params as Query)) {
    if (v !== undefined && v !== null && v !== '') sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

let onUnauthorized: () => void = () => {
  if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
    // The cookie is already invalid server-side; a full navigation resets all local state.
    window.location.assign('/login')
  }
}

/** Override what happens on a 401 (tests). */
export function setUnauthorizedHandler(fn: () => void): void {
  onUnauthorized = fn
}
export function handleUnauthorized(): void {
  onUnauthorized()
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  query?: object
  body?: unknown
  /** For auth endpoints: a 401 is an expected answer, not an expired session. */
  skipUnauthorized?: boolean
  headers?: Record<string, string>
}

/** Sensitive actions (save Settings, delete report) re-send the current password in this header. */
export const confirmHeader = (password: string): Record<string, string> => ({ 'X-Confirm-Password': password })

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}${buildQuery(opts.query)}`, {
    method: opts.method ?? 'GET',
    credentials: 'include',
    headers: { ...(opts.body === undefined ? {} : { 'Content-Type': 'application/json' }), ...opts.headers },
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  })
  if (res.status === 401 && !opts.skipUnauthorized) handleUnauthorized()
  if (!res.ok) {
    let detail = res.statusText || `HTTP ${res.status}`
    try {
      const data = (await res.json()) as { detail?: unknown }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}
