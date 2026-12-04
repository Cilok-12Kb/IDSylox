import { useEffect, useId, useRef, useState } from 'react'
import { effects } from '../../theme/effects'
import { accent } from '../../theme/tokens'
import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'

const L = effects.liquid

/**
 * Glass vessel filled with "liquid" up to `value` (0..100). Two sine-wave layers (SVG paths,
 * translated with CSS, different speeds) form the surface, with a few small bubbles inside.
 * Changing `value` raises/lowers the level smoothly (<= 800ms). With water effects off or motion
 * reduced the surface is flat and nothing moves (the level still updates, instantly).
 *
 * `from`/`to` set the liquid gradient (accent for model metrics, severity colors for threat).
 * The number is rendered as real text on top, not inside the SVG, so it stays readable.
 */
export function LiquidFill({
  value,
  from = accent.from,
  to = accent.to,
  label,
  size = 112,
  shape = 'circle',
  children,
}: {
  value: number
  from?: string
  to?: string
  label: string
  size?: number
  shape?: 'circle' | 'capsule'
  children?: React.ReactNode
}) {
  const uid = useId().replace(/:/g, '')
  const { waterEffects } = usePreferences()
  const motionAllowed = useMotionAllowed()
  const animated = waterEffects && motionAllowed
  const target = Math.max(0, Math.min(100, value))

  // Smoothly follow `target` (rAF tween, <= 800ms) unless animation is off.
  const [level, setLevel] = useState(animated ? 0 : target)
  const cur = useRef(level)
  useEffect(() => {
    if (!animated) {
      cur.current = target
      setLevel(target)
      return
    }
    const startV = cur.current
    const t0 = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const k = Math.min(1, (now - t0) / L.riseMs)
      const e = 1 - Math.pow(1 - k, 3)
      cur.current = startV + (target - startV) * e
      setLevel(cur.current)
      if (k < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, animated])

  const w = size
  const h = shape === 'capsule' ? Math.round(size * 1.5) : size
  const y = h - (h * level) / 100
  const amp = animated ? L.waveAmp : 0
  const wavePath = (offset: number) => {
    // two wavelengths across the (doubled) width so translating by -50% loops seamlessly
    const wl = w
    let d = `M0 ${y}`
    for (let x = 0; x <= wl * 2; x += 4) d += ` L${x} ${y + Math.sin((x / wl) * Math.PI * 2 + offset) * amp}`
    return `${d} L${wl * 2} ${h} L0 ${h} Z`
  }
  const radius = shape === 'circle' ? '9999px' : `${w / 2}px`

  return (
    <div
      className="relative shrink-0 overflow-hidden border border-line bg-black/30"
      style={{ width: w, height: h, borderRadius: radius }}
      role="img"
      aria-label={`${label}: ${Math.round(target)}%`}
    >
      <svg width={w} height={h} className="absolute inset-0" aria-hidden>
        <defs>
          <linearGradient id={`${uid}-g`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={from} stopOpacity="0.85" />
            <stop offset="100%" stopColor={to} stopOpacity="0.55" />
          </linearGradient>
        </defs>
        <g style={{ transformBox: 'fill-box' }}>
          <path
            d={wavePath(0)}
            fill={`url(#${uid}-g)`}
            opacity="0.55"
            style={animated ? { animation: `wave-x ${L.waveSlowMs}ms linear infinite` } : undefined}
          />
          <path
            d={wavePath(Math.PI)}
            fill={`url(#${uid}-g)`}
            style={animated ? { animation: `wave-x ${L.waveFastMs}ms linear infinite reverse` } : undefined}
          />
        </g>
        {animated &&
          Array.from({ length: L.bubbles }, (_, i) => (
            <circle
              key={i}
              cx={w * (0.25 + 0.17 * i)}
              cy={h}
              r={1.6 + (i % 2)}
              fill="rgba(255,255,255,0.55)"
              style={{ animation: `bubble-up ${2600 + i * 700}ms linear ${i * 450}ms infinite`, ['--rise' as string]: `${-(h - y) * 0.9}px` }}
            />
          ))}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        {children ?? <span className="font-display text-2xl font-semibold tabular-nums">{Math.round(target)}%</span>}
      </div>
      {/* glass sheen */}
      <div className="pointer-events-none absolute inset-0" style={{ borderRadius: radius, boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.18), inset 0 0 18px rgba(255,255,255,0.05)' }} />
    </div>
  )
}
