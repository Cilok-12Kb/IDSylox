import type { ElementType, ReactNode } from 'react'

/** glass-2: panels, sidebar, topbar. Use `radius` to drop the card radius for edge-attached bars. */
export function GlassPanel({
  as: Tag = 'div',
  className = '',
  square = false,
  children,
  ...rest
}: {
  as?: ElementType
  className?: string
  square?: boolean
  children?: ReactNode
  [key: string]: unknown
}) {
  return (
    <Tag className={`glass-2 ${square ? '!rounded-none' : ''} ${className}`} {...rest}>
      {children}
    </Tag>
  )
}
