import { AnimatePresence, motion } from 'motion/react'
import type { ReactNode } from 'react'
import { DUR, EASE } from '../../theme/motion'
import { useMotionAllowed } from '../../theme/usePreferences'

/**
 * Modal / drawer shell. The scrim has NO blur; only the dialog panel is glass-3,
 * so at most one extra backdrop-filter is active while it is open.
 * Modal: scale 0.96 -> 1 + fade. Drawer: slides in from the right. Only transform/opacity animate.
 * The glass panel itself is a plain element; the motion wrapper is its PARENT, so the panel's
 * backdrop-filter is never inside an element whose opacity is below 1.
 */
export function GlassModal({
  label,
  onClose,
  closeLabel = 'Close',
  variant = 'modal',
  z = 'z-50',
  panelClassName = '',
  onKeyDown,
  children,
}: {
  label: string
  onClose: () => void
  closeLabel?: string
  variant?: 'modal' | 'drawer'
  z?: string
  panelClassName?: string
  onKeyDown?: (e: React.KeyboardEvent) => void
  children: ReactNode
}) {
  const drawer = variant === 'drawer'
  const allowed = useMotionAllowed()
  const t = { duration: allowed ? DUR.base : 0, ease: EASE }
  const initial = !allowed ? false : drawer ? { x: 48 } : { scale: 0.96, y: 6 }
  return (
    <div
      className={`fixed inset-0 ${z} flex ${drawer ? 'justify-end' : 'items-start justify-center p-4 pt-[12vh]'}`}
      role="dialog"
      aria-modal="true"
      aria-label={label}
    >
      <motion.button
        type="button"
        tabIndex={-1}
        aria-label={closeLabel}
        className="absolute inset-0 bg-black/60"
        onClick={onClose}
        initial={allowed ? { opacity: 0 } : false}
        animate={{ opacity: 1 }}
        transition={t}
      />
      <motion.div
        className={drawer ? 'relative h-full w-full max-w-lg' : 'relative w-full max-w-xl'}
        initial={initial}
        animate={drawer ? { x: 0 } : { scale: 1, y: 0 }}
        transition={t}
      >
        <div
          className={`glass-3 relative ${drawer ? 'flex h-full w-full flex-col !rounded-none !border-y-0 !border-r-0' : 'w-full overflow-hidden'} ${panelClassName}`}
          onKeyDown={onKeyDown}
        >
          {children}
        </div>
      </motion.div>
    </div>
  )
}

/** Wrap a conditionally-rendered modal so it can animate out. */
export { AnimatePresence }
