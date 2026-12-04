import type { ReactNode } from 'react'

/** Pill badge. `tone` is a Tailwind color class pair (e.g. from SEVERITY_BADGE); `glow` adds a soft halo. */
export function GlassBadge({
  tone,
  glow = '',
  className = '',
  children,
}: {
  tone: string
  glow?: string
  className?: string
  children: ReactNode
}) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${tone} ${glow} ${className}`}>
      {children}
    </span>
  )
}
