import type { ReactNode } from 'react'

/** glass-1: regular card. The only place the card surface class is applied. */
export function GlassCard({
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
    <section className={`glass-1 p-4 ${className}`}>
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
