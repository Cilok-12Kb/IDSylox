import { useEffect, useRef, useState } from 'react'
import { classColors } from '../constants'
import { effects } from '../theme/effects'
import { useMotionAllowed, usePreferences } from '../theme/usePreferences'
import type { AttackClass, Severity } from '../types'

const E = effects.live
const rand = (a: number, b: number) => a + Math.random() * (b - a)

export interface LiveBubbleEvent {
  /** Unique id of the flow that produced the bubble. */
  id: string
  attackClass: AttackClass
  severity: Severity | null
}

interface Bubble {
  id: string
  x: number
  size: number
  rise: number
  dx: number
  ms: number
  rgb: string
  critical: boolean
  popping: boolean
}

const hexToRgb = (hex: string) => {
  const n = parseInt(hex.slice(1), 16)
  return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`
}

/**
 * Each new live flow releases one small bubble that rises inside the strip it occupies and pops at the top.
 * Benign = translucent white/gray. Malicious = tinted with its attack-class color (flat: never an accent
 * gradient, so class colors are not confused with the accent). Critical = bigger + a few sparks on pop.
 * Capped at 30 active bubbles (oldest removed). Lives in a dedicated strip ABOVE the chart, so it never
 * covers chart pixels, text, or table content.
 */
export function LiveBubbles({ event }: { event: LiveBubbleEvent | null }) {
  const [bubbles, setBubbles] = useState<Bubble[]>([])
  const box = useRef<HTMLDivElement>(null)
  const timers = useRef<ReturnType<typeof setTimeout>[]>([])
  const seen = useRef<string | null>(null)
  const { waterEffects } = usePreferences()
  const motionAllowed = useMotionAllowed()
  const enabled = waterEffects && motionAllowed

  useEffect(() => {
    const ts = timers.current
    return () => ts.forEach(clearTimeout)
  }, [])

  useEffect(() => {
    if (!enabled || !event || seen.current === event.id) return
    seen.current = event.id
    const width = box.current?.clientWidth ?? 400
    const critical = event.severity === 'critical'
    const size = critical ? rand(E.sizeCritical[0], E.sizeCritical[1]) : event.attackClass === 'Benign' ? rand(E.sizeBenign[0], E.sizeBenign[1]) : rand(E.sizeMalicious[0], E.sizeMalicious[1])
    const ms = rand(E.riseMs[0], E.riseMs[1])
    const b: Bubble = {
      id: event.id,
      x: rand(size, Math.max(size + 1, width - size)),
      size,
      rise: -(box.current?.clientHeight ?? 56) + size,
      dx: rand(-14, 14),
      ms,
      rgb: event.attackClass === 'Benign' ? '255,255,255' : hexToRgb(classColors[event.attackClass]),
      critical,
      popping: false,
    }
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setBubbles((cur) => [...cur, b].slice(-E.maxActive))
    timers.current.push(
      setTimeout(() => setBubbles((cur) => cur.map((x) => (x.id === b.id ? { ...x, popping: true } : x))), ms),
      setTimeout(() => setBubbles((cur) => cur.filter((x) => x.id !== b.id)), ms + E.popMs),
    )
  }, [event, enabled])

  if (!enabled) return <div className="h-0" aria-hidden />
  return (
    <div ref={box} className="pointer-events-none relative -mx-1 mb-1 h-14 overflow-hidden" aria-hidden>
      {bubbles.map((b) => (
        <span key={b.id} className="absolute bottom-0" style={{ left: b.x - b.size / 2, width: b.size, height: b.size }}>
          <span
            className="absolute inset-0 block rounded-full"
            style={{
              ['--rise' as string]: `${b.rise}px`,
              ['--dx' as string]: `${b.dx}px`,
              background: `radial-gradient(circle at 32% 30%, rgba(255,255,255,0.65) 0 12%, rgba(${b.rgb},0.05) 40%, rgba(${b.rgb},0.4) 100%)`,
              border: `1px solid rgba(${b.rgb},0.6)`,
              animation: b.popping ? `bubble-pop ${E.popMs}ms ease-out forwards` : `bubble-up ${b.ms}ms linear forwards`,
              transform: b.popping ? `translate3d(${b.dx}px, ${b.rise}px, 0)` : undefined,
            }}
          />
          {b.critical && b.popping &&
            Array.from({ length: E.sparks }, (_, i) => {
              const a = (i / E.sparks) * Math.PI * 2
              return (
                <span
                  key={i}
                  className="absolute left-1/2 top-1/2 h-1 w-1 rounded-full"
                  style={{
                    backgroundColor: `rgb(${b.rgb})`,
                    ['--sx' as string]: `${Math.cos(a) * E.sparkDistance + b.dx}px`,
                    ['--sy' as string]: `${Math.sin(a) * E.sparkDistance + b.rise}px`,
                    animation: `spark ${E.popMs}ms ease-out forwards`,
                  }}
                />
              )
            })}
        </span>
      ))}
    </div>
  )
}
