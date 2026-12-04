import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import { useAuth } from '../../auth/context'
import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'
import { PixelShield, type ShieldMode } from './PixelShield'
import './splash.css'

const SEEN_KEY = 'idsylox:splash-seen'
const INTRO_MS = 2300
const STATIC_MS = 400
const MAX_MS = 4000
const FADE_MS = 300

function alreadySeen(): boolean {
  try {
    return sessionStorage.getItem(SEEN_KEY) === '1'
  } catch {
    return false
  }
}

/** Bubble layout copied from the reference (left offset px, size px, delay s, duration s). */
const BUBBLES: ReadonlyArray<readonly [number, number, string, string]> = [
  [-150, 10, '0.2s', '5.5s'],
  [-90, 6, '1.6s', '4.6s'],
  [-30, 14, '0.9s', '6.2s'],
  [40, 8, '2.4s', '5.0s'],
  [110, 12, '0.5s', '5.8s'],
  [160, 6, '3.1s', '4.4s'],
  [-190, 7, '3.6s', '5.2s'],
]

export function Bubbles({ rise = 420, scale = 1 }: { rise?: number; scale?: number }) {
  return (
    <div aria-hidden="true" style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      {BUBBLES.map(([x, s, d, t], i) => (
        <span
          key={i}
          className="splash-bub"
          style={{ left: `calc(50% + ${x * scale}px)`, width: s * scale, height: s * scale, '--d': d, '--t': t, '--rise': `${rise}px` } as CSSProperties}
        />
      ))}
    </div>
  )
}

/** Wordmark + tagline (same styling as the reference). */
function SplashWordmark() {
  return (
    <div className="splash-wm" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
      <p style={{ margin: 0, fontFamily: "'Space Grotesk', sans-serif", fontSize: 56, fontWeight: 600, lineHeight: 1, letterSpacing: '-0.03em' }}>
        <span className="text-grad">ID</span>
        Sylox
      </p>
      <p style={{ margin: 0, fontSize: 12, fontWeight: 500, letterSpacing: '0.32em', textTransform: 'uppercase', color: '#A1A1AA' }}>
        Network Intrusion Detection
      </p>
    </div>
  )
}

/**
 * First-load splash (once per browser session). Plays the intro ONCE and rests on the complete logo.
 * Closes (300 ms fade) when BOTH the intro finished AND the auth check finished; hard cap 4 s.
 * Click or Esc skips. Reduced motion: static logo 400 ms. Water effects OFF: no bubbles.
 */
export function SplashScreen() {
  const { status } = useAuth()
  const motionAllowed = useMotionAllowed()
  const { waterEffects } = usePreferences()
  const [visible, setVisible] = useState(() => !alreadySeen())
  const [leaving, setLeaving] = useState(false)
  const [introDone, setIntroDone] = useState(false)
  const leavingRef = useRef(false)

  const close = useCallback(() => {
    if (leavingRef.current) return
    leavingRef.current = true
    setLeaving(true)
  }, [])

  useEffect(() => {
    if (!visible) return
    try {
      sessionStorage.setItem(SEEN_KEY, '1')
    } catch {
      /* storage unavailable: the splash may show again on reload */
    }
    const intro = setTimeout(() => setIntroDone(true), motionAllowed ? INTRO_MS : STATIC_MS)
    const cap = setTimeout(close, MAX_MS)
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => {
      clearTimeout(intro)
      clearTimeout(cap)
      window.removeEventListener('keydown', onKey)
    }
  }, [visible, motionAllowed, close])

  useEffect(() => {
    if (introDone && status !== 'checking') close()
  }, [introDone, status, close])

  useEffect(() => {
    if (!leaving) return
    const t = setTimeout(() => setVisible(false), FADE_MS)
    return () => clearTimeout(t)
  }, [leaving])

  if (!visible) return null
  const mode: ShieldMode = motionAllowed ? 'intro' : 'idle'

  return (
    <div
      className={`splash-root${leaving ? ' splash-leaving' : ''}`}
      data-splash={motionAllowed ? 'intro' : 'static'}
      role="status"
      aria-label="Loading IDSylox"
      onClick={close}
    >
      {motionAllowed && waterEffects && <Bubbles />}
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 22 }}>
        <PixelShield mode={mode} size={168} />
        <SplashWordmark />
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, marginTop: 10 }}>
          <div style={{ width: 220, height: 3, borderRadius: 3, background: 'rgba(255,255,255,0.10)', overflow: 'hidden' }}>
            <div className="splash-bar" style={{ width: '100%', height: '100%', borderRadius: 3, background: 'linear-gradient(90deg, #22D3EE, #A78BFA)' }} />
          </div>
          <p style={{ margin: 0, fontSize: 13, color: '#A1A1AA' }}>Initializing detection engine</p>
          <p style={{ margin: 0, fontSize: 11, color: '#71717A' }}>Click or press Esc to skip</p>
        </div>
      </div>
    </div>
  )
}
