import type { Variants } from 'motion/react'
import { motionTokens } from './tokens'

/** Easing / durations derived from tokens.ts (single source), in the shapes `motion` expects. */
export const EASE = motionTokens.ease as unknown as [number, number, number, number]
export const DUR = {
  fast: motionTokens.fast / 1000,
  base: motionTokens.base / 1000,
  slow: motionTokens.slow / 1000,
} as const

/**
 * Page wrapper: ONLY orchestrates the stagger (40ms between cards).
 * It must not animate opacity/filter itself: an ancestor with opacity < 1 would turn into a
 * "backdrop root" and the glass cards inside would lose their blur while it fades.
 */
export const pageVariants: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.04 } },
}

/** Card / header entrance: fade + 8px slide (transform + opacity only). */
export const itemVariants: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: DUR.base, ease: EASE } },
}
