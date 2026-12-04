import type { ReactNode } from 'react'
import { SEVERITY_BADGE, SEVERITY_LABEL, classColors } from '../../constants'
import type { AttackClass, Severity } from '../../types'
import { GlassBadge } from './GlassBadge'
import { GlassCard } from './GlassCard'

export { Backdrop } from './Backdrop'
export { GlassBadge } from './GlassBadge'
export { GlassButton, buttonClass } from './GlassButton'
export { GlassCard } from './GlassCard'
export { GlassInput, GlassSelect, inputClass } from './GlassInput'
export { GlassModal } from './GlassModal'
export { GlassPanel } from './GlassPanel'
export { GlassTooltip } from './GlassTooltip'
export { useApplySolidSurfaces, useSolidSurfaces } from './useSolidSurfaces'

/** Backwards-compatible name used across pages. */
export const Card = GlassCard

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-ctl bg-line ${className}`} aria-hidden />
}

/** Soft halo for the two most urgent severities (same colors as the badge, low opacity). */
const SEVERITY_GLOW: Record<Severity, string> = {
  critical: 'shadow-glow-critical',
  high: 'shadow-glow-high',
  medium: '',
  low: '',
}

/** Severity is conveyed by text label as well as color (PRD §11.1). */
export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <GlassBadge tone={SEVERITY_BADGE[severity]} glow={SEVERITY_GLOW[severity]}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {SEVERITY_LABEL[severity]}
    </GlassBadge>
  )
}

export function ClassDot({ attackClass }: { attackClass: AttackClass }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: classColors[attackClass] }} aria-hidden />
      {attackClass}
    </span>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="glass-1 flex flex-col items-center gap-3 p-10 text-center" role="alert">
      <p className="font-medium text-sev-critical-fg">Something went wrong</p>
      <p className="text-muted">{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="min-h-11 rounded-ctl bg-accent px-4 font-medium text-accent-fg">
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="glass-1 flex flex-col items-center gap-2 p-10 text-center">
      <p className="font-medium">{title}</p>
      {hint && <p className="text-muted">{hint}</p>}
      {action}
    </div>
  )
}

/** Generic page-level loading placeholder. */
export function PageSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-9 w-56" />
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-14" />)}
    </div>
  )
}
