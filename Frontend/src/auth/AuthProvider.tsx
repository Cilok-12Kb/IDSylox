import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import * as authService from '../services/auth'
import type { User } from '../types'
import { AuthContext, type AuthStatus } from './context'

/** Checks the session once on load; exposes login/logout. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('checking')
  const [user, setUser] = useState<User | null>(null)

  useEffect(() => {
    let alive = true
    authService.getSession().then(
      (u) => {
        if (!alive) return
        setUser(u)
        setStatus(u ? 'authenticated' : 'anonymous')
      },
      () => {
        if (alive) setStatus('anonymous')
      },
    )
    return () => {
      alive = false
    }
  }, [])

  const login = useCallback(async (email: string, password: string, remember: boolean) => {
    const u = await authService.login(email, password, remember)
    setUser(u)
    setStatus('authenticated')
    return u
  }, [])

  const logout = useCallback(async () => {
    try {
      await authService.logout()
    } finally {
      setUser(null)
      setStatus('anonymous')
    }
  }, [])

  const value = useMemo(() => ({ status, user, login, logout }), [status, user, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
