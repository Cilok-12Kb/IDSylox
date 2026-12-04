import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { itemVariants } from '../../theme/motion'

/**
 * Entrance for a card/header: fade + 8px slide. It inherits `hidden`/`show` from the page wrapper
 * (PageTransition in MainLayout), which staggers siblings by 40ms. Outside a page wrapper (e.g. a
 * card that mounts later, such as a modal's content) there is no parent variant, so it simply
 * renders in its final state.
 *
 * Only the OUTER element animates (transform + opacity). The glass surface is its child, so the
 * backdrop-filter is never on the same element as an opacity animation... while the entrance
 * runs (~220ms) the blur is briefly inactive, which is the accepted cost of a fade-in.
 */
export function Reveal({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <motion.div variants={itemVariants} className={className}>
      {children}
    </motion.div>
  )
}
