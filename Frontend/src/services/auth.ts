import type { User } from '../types'

/**
 * Auth service.
 *
 * TEMPORARY MOCK until backend auth lands (Phase B1). With VITE_USE_MOCK !== 'false' (default),
 * any valid email + a password of >= 8 chars signs in (600 ms delay); "wrongpassword" is always
 * rejected so the error UI can be tested. The mock session lives in sessionStorage.
 *
 * API mode (VITE_USE_MOCK=false): POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me
 * with credentials: 'include'. The backend sets an httpOnly cookie; the frontend NEVER stores a
 * token in localStorage/sessionStorage.
 */
const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false'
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

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`/api/auth${path}`, { credentials: 'include', headers: { 'Content-Type': 'application/json' }, ...init })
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
  const res = await apiFetch('/login', { method: 'POST', body: JSON.stringify({ email, password, remember }) })
  if (!res.ok) throw new AuthError()
  return (await res.json()) as User
}

export async function logout(): Promise<void> {
  if (USE_MOCK) {
    try {
      sessionStorage.removeItem(SESSION_KEY)
    } catch {
      /* ignore */
    }
    return
  }
  await apiFetch('/logout', { method: 'POST' })
}

export async function getSession(): Promise<User | null> {
  if (USE_MOCK) {
    await wait(150)
    return readMock()
  }
  try {
    const res = await apiFetch('/me')
    return res.ok ? ((await res.json()) as User) : null
  } catch {
    return null
  }
}
