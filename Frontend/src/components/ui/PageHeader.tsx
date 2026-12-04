import type { LucideIcon } from 'lucide-react'
import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { motion } from 'motion/react'
import { Link } from 'react-router-dom'
import { itemVariants } from '../../theme/motion'

export interface Crumb {
  label: string
  to?: string
}

/**
 * Consistent page header: breadcrumb (detail pages), gradient title, 1-line subtitle, actions on the right.
 * The title is >= 24px, so gradient text is allowed; the subtitle/breadcrumb are small and stay plain gray.
 */
export function PageHeader({
  title,
  subtitle,
  actions,
  crumbs,
  icon: Icon,
}: {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  crumbs?: Crumb[]
  icon?: LucideIcon
}) {
  return (
    <motion.header variants={itemVariants} className="space-y-2">
      {crumbs && crumbs.length > 0 && (
        <nav aria-label="Breadcrumb" className="no-print">
          <ol className="flex flex-wrap items-center gap-1 text-xs text-muted">
            {crumbs.map((c, i) => (
              <li key={c.label} className="flex items-center gap-1">
                {i > 0 && <ChevronRight size={12} aria-hidden />}
                {c.to ? (
                  <Link to={c.to} className="hover:text-fg hover:underline">{c.label}</Link>
                ) : (
                  <span aria-current="page" className="text-fg-2">{c.label}</span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
        <div className="min-w-0">
          <h1 className="t-page flex items-center gap-3">
            {Icon && <Icon size={24} className="shrink-0 text-fg-2" aria-hidden />}
            <span className="text-grad">{title}</span>
          </h1>
          {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
      </div>
    </motion.header>
  )
}
