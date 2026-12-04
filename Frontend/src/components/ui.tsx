import type { ReactNode } from 'react'
import { SEVERITY_BADGE, SEVERITY_LABEL, classColors } from '../constants'
import type { AttackClass, Severity } from '../types'

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-ctl bg-line/60 ${className}`} aria-hidden />
}

/** Severity is conveyed by text label as well as color (PRD §11.1). */
export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${SEVERITY_BADGE[severity]}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {SEVERITY_LABEL[severity]}
    </span>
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

export function Card({
  title,
  action,
  children,
  className = '',
}: {
  title?: string
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`card p-4 ${className}`}>
      {title && (
        <header className="mb-3 flex items-center justify-between gap-2">
          <h2 className="font-display text-base font-semibold">{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card flex flex-col items-center gap-3 p-10 text-center" role="alert">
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
    <div className="card flex flex-col items-center gap-2 p-10 text-center">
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
