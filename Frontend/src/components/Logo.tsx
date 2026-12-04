import markFull from '../assets/brand/idsylox-mark.svg'
import markSimple from '../assets/brand/idsylox-mark-simple.svg'

export type LogoVariant = 'horizontal' | 'stacked' | 'mark'

interface LogoProps {
  variant?: LogoVariant
  /** Mark size in px. Below 48px the simplified mark is used. */
  size?: number
  /** Show "NETWORK INTRUSION DETECTION" under the wordmark. */
  tagline?: boolean
  className?: string
}

export function LogoMark({ size = 28, className = '' }: { size?: number; className?: string }) {
  return <img src={size < 48 ? markSimple : markFull} width={size} height={size} alt="" aria-hidden className={`shrink-0 ${className}`} />
}

export function Wordmark({ size = 20 }: { size?: number }) {
  return (
    <span className="font-display font-semibold leading-none tracking-tight" style={{ fontSize: size }}>
      <span className="text-grad">ID</span>
      <span className="text-fg">Sylox</span>
    </span>
  )
}

export function Logo({ variant = 'horizontal', size, tagline = false, className = '' }: LogoProps) {
  const tag = tagline && (
    <span className="font-sans text-[10px] font-medium uppercase tracking-[0.32em] text-muted">Network Intrusion Detection</span>
  )
  if (variant === 'mark') {
    return <span className={`inline-flex ${className}`} role="img" aria-label="IDSylox"><LogoMark size={size ?? 28} /></span>
  }
  if (variant === 'stacked') {
    const s = size ?? 96
    return (
      <div className={`flex flex-col items-center gap-3 text-center ${className}`} role="img" aria-label="IDSylox">
        <LogoMark size={s} />
        <Wordmark size={Math.round(s * 0.33)} />
        {tag}
      </div>
    )
  }
  const s = size ?? 28
  return (
    <div className={`flex items-center gap-2.5 ${className}`} role="img" aria-label="IDSylox">
      <LogoMark size={s} />
      <div className="flex flex-col gap-1">
        <Wordmark size={Math.max(18, Math.round(s * 0.7))} />
        {tag}
      </div>
    </div>
  )
}
