import type { ButtonHTMLAttributes } from 'react'
import { useRipple } from './Ripple'

type Variant = 'primary' | 'ghost' | 'danger'

const VARIANT: Record<Variant, string> = {
  primary: 'btn-primary',
  ghost: 'glass-ctl',
  danger: 'border border-sev-critical-fg/50 bg-sev-critical-bg text-sev-critical-fg hover:bg-sev-critical-bg/80',
}

export const buttonClass = (variant: Variant = 'ghost', extra = '') =>
  `inline-flex min-h-11 items-center justify-center gap-2 rounded-ctl px-4 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT[variant]} ${extra}`

export function GlassButton({
  variant = 'ghost',
  className = '',
  type = 'button',
  children,
  onPointerDown,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const { onPointerDown: ripple, ripples } = useRipple({ primary: variant === 'primary' })
  return (
    <button
      type={type}
      className={buttonClass(variant, `relative overflow-hidden ${className}`)}
      onPointerDown={(e) => {
        ripple(e)
        onPointerDown?.(e)
      }}
      {...rest}
    >
      {children}
      {ripples}
    </button>
  )
}
