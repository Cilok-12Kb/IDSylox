import { useEffect, useState } from 'react'
import { useMotionAllowed } from '../theme/usePreferences'

/**
 * Chart animation gate: true only for the first render (then false), so live data updates
 * never replay the whole chart animation. Always false when motion is reduced.
 */
export function useMountAnimation(ms = 900): boolean {
  const allowed = useMotionAllowed()
  const [first, setFirst] = useState(true)
  useEffect(() => {
    const t = setTimeout(() => setFirst(false), ms)
    return () => clearTimeout(t)
  }, [ms])
  return first && allowed
}
