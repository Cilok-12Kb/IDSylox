import { Inbox, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { SEVERITY_BADGE, SEVERITY_LABEL, classColors } from '../../constants'
import { colors } from '../../theme/tokens'
import type { AttackClass, Severity } from '../../types'
import { GlassBadge } from './GlassBadge'
import { GlassButton } from './GlassButton'
import { GlassCard } from './GlassCard'

export { AnimatedNumber } from './AnimatedNumber'
export { GooLive } from './GooLive'
export { LiquidFill } from './LiquidFill'
export { useRipple } from './Ripple'
export { Reveal } from './Reveal'
export { Backdrop } from './Backdrop'
export { GlassBadge } from './GlassBadge'
export { GlassButton, buttonClass } from './GlassButton'
export { CardHeader, GlassCard } from './GlassCard'
export { PageHeader, type Crumb } from './PageHeader'
export { GlassInput, GlassSelect, inputClass } from './GlassInput'
export { GlassModal } from './GlassModal'
export { GlassPanel } from './GlassPanel'
export { GlassTooltip } from './GlassTooltip'

/** Backwards-compatible name used across pages. */
export const Card = GlassCard

export function Skeleton({ className = '' }: { className?: string }) {
  return (
    <div className={`relative overflow-hidden rounded-ctl bg-line ${className}`} aria-hidden>
      <div
        className="absolute inset-0 motion-reduce:hidden"
        style={{ backgroundImage: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.10), transparent)', animation: 'shimmer 1.6s var(--ease) infinite' }}
      />
    </div>
  )
}

/** Soft halo for the two most urgent severities (same colors as the badge, low opacity). */
const SEVERITY_GLOW: Record<Severity, string> = {
  critical: 'shadow-glow-critical',
  high: 'shadow-glow-high',
  medium: '',
  low: '',
}

/** The dot of Critical/High glows in its OWN severity color (static: no repeated shadow animation). */
const SEVERITY_DOT_GLOW: Record<Severity, string | undefined> = {
  critical: `0 0 6px 1px ${colors.sev.critical.fg}`,
  high: `0 0 6px 1px ${colors.sev.high.fg}`,
  medium: undefined,
  low: undefined,
}

/** Severity is conveyed by text label as well as color (PRD §11.1). */
export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <GlassBadge tone={SEVERITY_BADGE[severity]} glow={`${SEVERITY_GLOW[severity] ?? ''} ${severity === 'critical' ? 'badge-ring' : ''}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" style={{ boxShadow: SEVERITY_DOT_GLOW[severity] }} aria-hidden />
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
      <TriangleAlert size={44} strokeWidth={1.25} className="text-sev-critical-fg" aria-hidden />
      <p className="t-section text-sev-critical-fg">Something went wrong</p>
      <p className="max-w-md text-muted">{message}</p>
      {onRetry && <GlassButton variant="primary" onClick={onRetry}>Retry</GlassButton>}
    </div>
  )
}

/** Large outline icon + title + one sentence + optional action. */
export function EmptyState({ title, hint, action, icon: Icon = Inbox }: { title: string; hint?: string; action?: ReactNode; icon?: LucideIcon }) {
  return (
    <div className="glass-1 flex flex-col items-center gap-3 p-12 text-center">
      <span className="glass-chip flex h-16 w-16 items-center justify-center text-fg-2">
        <Icon size={32} strokeWidth={1.25} aria-hidden />
      </span>
      <p className="t-section">{title}</p>
      {hint && <p className="max-w-md text-muted">{hint}</p>}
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
