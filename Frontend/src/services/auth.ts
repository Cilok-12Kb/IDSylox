import type { User } from '../types'
import { ApiError, USE_MOCK, request } from './http'

/**
 * Auth service.
 *
 * Mock mode (VITE_USE_MOCK !== 'false'): any valid email + a password of >= 8 chars signs in
 * (600 ms delay); "wrongpassword" is always rejected. The mock session lives in sessionStorage.
 *
 * API mode (VITE_USE_MOCK=false): POST /auth/login, POST /auth/logout, GET /auth/me with
 * credentials: 'include'. The backend sets an httpOnly cookie; the frontend NEVER stores a
 * token in localStorage/sessionStorage.
 */
const SESSION_KEY = 'idsylox:mock-session'
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export class AuthError extends Error {
  constructor(message = 'Invalid email or password') {
    super(message)
    this.name = 'AuthError'
  }
}

const wait = (ms: number) => new Promise<void>((r) => setTimeout(r, ms))

function mockUserFor(email: string): User {
  const local = email.split('@')[0]
  const name = local.split(/[._-]+/).filter(Boolean).map((p) => p.charAt(0).toUpperCase() + p.slice(1)).join(' ')
  return { id: `u-${local.toLowerCase()}`, name: name || 'User', email, role: 'analyst' }
}

function readMock(): User | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    return raw ? (JSON.parse(raw) as User) : null
  } catch {
    return null
  }
}

/** `remember` is forwarded to the backend (cookie lifetime); the mock ignores it. */
export async function login(email: string, password: string, remember: boolean): Promise<User> {
  if (USE_MOCK) {
    await wait(600)
    if (!EMAIL_RE.test(email) || password.length < 8 || password === 'wrongpassword') throw new AuthError()
    const user = mockUserFor(email)
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(user))
    } catch {
      /* storage unavailable: session lasts until reload */
    }
    return user
  }
  try {
    return await request<User>('/auth/login', { method: 'POST', body: { email, password, remember }, skipUnauthorized: true })
  } catch (e) {
    // Same message for wrong email/password; 429 and network errors keep their own text.
    if (e instanceof ApiError && e.status === 401) throw new AuthError()
    if (e instanceof ApiError && e.status === 429) throw new AuthError('Too many attempts. Try again in a minute.')
    throw new AuthError('Cannot reach the server. Try again.')
  }
}

/** Always succeeds locally, even if the server is unreachable or the session already expired. */
export async function logout(): Promise<void> {
  if (USE_MOCK) {
    try {
      sessionStorage.removeItem(SESSION_KEY)
    } catch {
      /* ignore */
    }
    return
  }
  try {
    await request<void>('/auth/logout', { method: 'POST', skipUnauthorized: true })
  } catch {
    /* the local state is cleared by the caller regardless */
  }
}

export async function getSession(): Promise<User | null> {
  if (USE_MOCK) {
    await wait(150)
    return readMock()
  }
  try {
    return await request<User>('/auth/me', { skipUnauthorized: true })
  } catch {
    return null
  }
}
