import type { LucideIcon } from 'lucide-react'
import { motion } from 'motion/react'
import { itemVariants } from '../../theme/motion'
import type { ReactNode } from 'react'

/** Card header: small icon in a 28px glass tile + title (18/600) + actions on the right. */
export function CardHeader({ title, icon: Icon, action }: { title: ReactNode; icon?: LucideIcon; action?: ReactNode }) {
  return (
    <header className="mb-4 flex items-center justify-between gap-3">
      <div className="flex min-w-0 items-center gap-2.5">
        {Icon && (
          <span className="glass-chip flex h-7 w-7 shrink-0 items-center justify-center text-fg-2">
            <Icon size={15} aria-hidden />
          </span>
        )}
        <h2 className="t-section truncate">{title}</h2>
      </div>
      {action}
    </header>
  )
}

/** glass-1: regular card (20px padding). `interactive` adds the gradient hover border + lift. */
export function GlassCard({
  title,
  icon,
  action,
  children,
  className = '',
  interactive = false,
}: {
  title?: ReactNode
  icon?: LucideIcon
  action?: ReactNode
  children: ReactNode
  className?: string
  interactive?: boolean
}) {
  return (
    <motion.section variants={itemVariants} className={`glass-1 p-5 ${interactive ? 'grad-border card-hover' : ''} ${className}`}>
      {title && <CardHeader title={title} icon={icon} action={action} />}
      {children}
    </motion.section>
  )
}
