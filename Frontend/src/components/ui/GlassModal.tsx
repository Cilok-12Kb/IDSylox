import type { ReactNode } from 'react'

/**
 * Modal / drawer shell. The scrim has NO blur; only the dialog panel is glass-3,
 * so at most one extra backdrop-filter is active while it is open.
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
  return (
    <div
      className={`fixed inset-0 ${z} flex ${drawer ? 'justify-end' : 'items-start justify-center p-4 pt-[12vh]'}`}
      role="dialog"
      aria-modal="true"
      aria-label={label}
    >
      <button type="button" tabIndex={-1} aria-label={closeLabel} className="absolute inset-0 bg-black/60" onClick={onClose} />
      <div
        className={`glass-3 relative ${drawer ? 'flex h-full w-full max-w-lg flex-col !rounded-none !border-y-0 !border-r-0' : 'w-full max-w-xl overflow-hidden'} ${panelClassName}`}
        onKeyDown={onKeyDown}
      >
        {children}
      </div>
    </div>
  )
}
