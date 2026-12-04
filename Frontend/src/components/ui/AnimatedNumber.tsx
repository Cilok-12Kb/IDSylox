import { animate } from 'motion/react'
import { useLayoutEffect, useRef } from 'react'
import { EASE } from '../../theme/motion'
import { useMotionAllowed } from '../../theme/usePreferences'

/**
 * Count-up number (<= 600ms): counts from the previous value to the new one, on mount and on
 * every change. Writes straight to the DOM (no React re-render per frame). With motion off it
 * just shows the value. Tabular figures keep the width stable while counting.
 */
export function AnimatedNumber({ value, decimals = 0, className = '' }: { value: number; decimals?: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null)
  const from = useRef(0)
  const allowed = useMotionAllowed()

  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const fmt = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
    if (!allowed) {
      el.textContent = fmt(value)
      from.current = value
      return
    }
    const controls = animate(from.current, value, {
      duration: 0.6,
      ease: EASE,
      onUpdate: (v) => {
        from.current = v
        el.textContent = fmt(v)
      },
    })
    return () => controls.stop()
  }, [value, decimals, allowed])

  return <span ref={ref} className={`tabular-nums ${className}`} />
}
