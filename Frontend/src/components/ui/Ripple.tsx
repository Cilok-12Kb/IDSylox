import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'
import { effects } from '../../theme/effects'
import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'

const R = effects.ripple

interface Wave {
  id: number
  x: number
  y: number
  size: number
}

/**
 * Click ripple. Usage: `const { onPointerDown, ripples } = useRipple({ primary })`, then put
 * `onPointerDown` on the element and render `{ripples}` inside it. The element must be `relative`
 * and `overflow-hidden`: that clips the circle to its box and radius.
 * Off when water effects are disabled or motion is reduced. Never used on tables, canvases or text.
 */
export function useRipple({ primary = false }: { primary?: boolean } = {}) {
  const [waves, setWaves] = useState<Wave[]>([])
  const seq = useRef(0)
  const timers = useRef<ReturnType<typeof setTimeout>[]>([])
  const { waterEffects } = usePreferences()
  const motionAllowed = useMotionAllowed()
  const enabled = waterEffects && motionAllowed

  useEffect(() => () => timers.current.forEach(clearTimeout), [])

  const onPointerDown = useCallback(
    (e: ReactPointerEvent<HTMLElement>) => {
      if (!enabled || e.button !== 0) return
      const box = e.currentTarget.getBoundingClientRect()
      const id = ++seq.current
      const size = Math.max(box.width, box.height) * 2
      setWaves((w) => [...w, { id, x: e.clientX - box.left, y: e.clientY - box.top, size }])
      timers.current.push(setTimeout(() => setWaves((w) => w.filter((x) => x.id !== id)), R.durationMs + 40))
    },
    [enabled],
  )

  const ripples = waves.map((w) => (
    <span
      key={w.id}
      aria-hidden
      className="ripple-wave pointer-events-none absolute rounded-full"
      style={{
        left: w.x - w.size / 2,
        top: w.y - w.size / 2,
        width: w.size,
        height: w.size,
        background: primary
          ? `radial-gradient(circle, ${R.primaryFrom}66, ${R.primaryTo}33 60%, transparent 70%)`
          : `radial-gradient(circle, rgba(255,255,255,${R.alpha}), rgba(255,255,255,${R.alpha / 3}) 60%, transparent 70%)`,
        animationDuration: `${R.durationMs}ms`,
      }}
    />
  ))
  return { onPointerDown, ripples }
}
