import { DUR, EASE } from '../theme/motion'
import { useMotionAllowed } from '../theme/usePreferences'

/** New chat message: fade up (transform + opacity); no animation when motion is reduced. */
export function useFadeUp() {
  const allowed = useMotionAllowed()
  return allowed
    ? { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, transition: { duration: DUR.base, ease: EASE } }
    : {}
}
