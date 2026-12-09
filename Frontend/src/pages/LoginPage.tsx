import { AlertCircle, Eye, EyeOff, Loader2, TriangleAlert } from 'lucide-react'
import { useState, type CSSProperties, type FormEvent, type KeyboardEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import pkg from '../../package.json'
import { useAuth } from '../auth/context'
import { LogoLoader } from '../components/brand/LogoLoader'
import { Logo, Wordmark } from '../components/Logo'
import { Backdrop } from '../components/ui'
import { useApplyPreferences } from '../theme/usePreferences'
import './login.css'

const POINTS = [
  'Adaptive-resolution flow-as-image CNN',
  '10 attack classes · NF-UNSW-NB15-v3',
  'AI-assisted incident response',
]

const stagger = (i: number) => ({ '--i': i }) as CSSProperties

export function LoginPage() {
  const { status, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [show, setShow] = useState(false)
  const [caps, setCaps] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  const [shaking, setShaking] = useState(false)
  useApplyPreferences()

  const from = (location.state as { from?: { pathname: string; search?: string; hash?: string } } | null)?.from
  const target = from ? `${from.pathname}${from.search ?? ''}${from.hash ?? ''}` : '/'

  if (status === 'authenticated' && !busy) return <Navigate to={target} replace />

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => setCaps(e.getModifierState('CapsLock'))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError(false)
    try {
      await login(email.trim(), password, remember)
      navigate(target, { replace: true })
    } catch {
      setError(true)
      setShaking(true)
      setBusy(false)
    }
  }

  return (
    <div className="relative flex min-h-full items-center justify-center overflow-y-auto p-4 sm:p-8">
      <Backdrop />
      <div className="grid w-full max-w-5xl items-center gap-8 lg:grid-cols-2 lg:gap-16">
        <section className="login-fade hidden flex-col items-center gap-6 text-center lg:flex" aria-label="About IDSylox">
          <LogoLoader size="lg" variant="idle" />
          <div className="flex flex-col items-center gap-2">
            <Wordmark size={48} />
            <p className="font-sans text-xs font-medium uppercase tracking-[0.32em] text-muted">Network Intrusion Detection</p>
          </div>
          <ul className="space-y-2 text-fg-2">
            {POINTS.map((p) => <li key={p}>{p}</li>)}
          </ul>
        </section>

        <div className="mx-auto w-full max-w-md">
          <div className="login-fade mb-6 flex justify-center lg:hidden"><Logo variant="horizontal" size={40} /></div>
          <div
            className={`glass-3 p-6 sm:p-8 ${shaking ? 'login-shake' : 'login-card'}`}
            onAnimationEnd={(e) => { if (e.animationName === 'login-shake') setShaking(false) }}
          >
            <h1 className="login-field font-display text-2xl font-semibold" style={stagger(0)}>Sign in to IDSylox</h1>
            <form onSubmit={(e) => void submit(e)} className="mt-6 space-y-4" noValidate>
              <label className="login-field block space-y-1.5" style={stagger(1)}>
                <span className="text-fg-2">Email</span>
                <input
                  type="email"
                  name="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="glass-ctl min-h-11 w-full px-3 placeholder:text-dim"
                />
              </label>
              <div className="login-field space-y-1.5" style={stagger(2)}>
                <label htmlFor="login-password" className="block text-fg-2">Password</label>
                <div className="relative">
                  <input
                    id="login-password"
                    type={show ? 'text' : 'password'}
                    name="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    onKeyDown={onKey}
                    onKeyUp={onKey}
                    onBlur={() => setCaps(false)}
                    className="glass-ctl min-h-11 w-full px-3 pr-12 placeholder:text-dim"
                  />
                  <button
                    type="button"
                    onClick={() => setShow((s) => !s)}
                    aria-label={show ? 'Hide password' : 'Show password'}
                    aria-pressed={show}
                    className="absolute right-0 top-0 flex h-11 w-11 items-center justify-center text-fg-2 hover:text-fg"
                  >
                    {show ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
                  </button>
                </div>
                {caps && (
                  <p role="status" className="flex items-center gap-1.5 text-xs text-flagged-fg">
                    <TriangleAlert size={14} aria-hidden /> Caps Lock is on
                  </p>
                )}
              </div>
              <label className="login-field flex min-h-11 cursor-pointer items-center gap-2.5" style={stagger(3)}>
                <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="h-4 w-4 accent-accent" />
                <span className="text-fg-2">Keep me signed in</span>
              </label>
              {error && (
                <p role="alert" className="flex items-center gap-2 rounded-ctl bg-sev-critical-bg px-3 py-2 text-sev-critical-fg">
                  <AlertCircle size={16} aria-hidden /> Invalid email or password
                </p>
              )}
              <button
                type="submit"
                disabled={busy}
                className="login-field btn-primary flex min-h-11 w-full items-center justify-center gap-2 rounded-ctl px-5 font-medium disabled:opacity-70"
                style={stagger(4)}
              >
                {busy && <Loader2 size={16} className="animate-spin" aria-hidden />}
                {busy ? 'Signing in…' : 'Sign in'}
              </button>
            </form>
            <p className="mt-5 text-center text-xs text-muted">Accounts are created via the IDSylox CLI (scripts/create_user.py).</p>
          </div>
          <p className="num mt-4 text-center text-xs text-dim">Lab environment · v{pkg.version}</p>
        </div>
      </div>
    </div>
  )
}

