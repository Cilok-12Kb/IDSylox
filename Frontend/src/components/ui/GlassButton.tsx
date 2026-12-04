import type { ButtonHTMLAttributes } from 'react'

type Variant = 'primary' | 'ghost' | 'danger'

const VARIANT: Record<Variant, string> = {
  primary: 'bg-accent text-accent-fg hover:bg-accent/90',
  ghost: 'glass-ctl',
  danger: 'border border-sev-critical-fg/50 bg-sev-critical-bg text-sev-critical-fg hover:bg-sev-critical-bg/80',
}

export const buttonClass = (variant: Variant = 'ghost', extra = '') =>
  `inline-flex min-h-11 items-center justify-center gap-2 rounded-ctl px-4 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT[variant]} ${extra}`

export function GlassButton({
  variant = 'ghost',
  className = '',
  type = 'button',
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button type={type} className={buttonClass(variant, className)} {...rest} />
}
