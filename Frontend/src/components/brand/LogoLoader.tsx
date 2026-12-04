import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'
import { PixelShield } from './PixelShield'
import { Bubbles } from './SplashScreen'
import './splash.css'

const PX = { sm: 48, md: 96, lg: 200 } as const

/**
 * Animated Pixel Shield.
 * loop = full cycle like the reference (Suspense fallbacks, long loads).
 * idle = complete logo + slow scan line + bubbles (login brand panel; no dissolve).
 * Bubbles only when "Efek gelembung & air" is ON and motion is allowed.
 */
export function LogoLoader({ size = 'md', variant = 'loop' }: { size?: 'sm' | 'md' | 'lg'; variant?: 'loop' | 'idle' }) {
  const px = PX[size]
  const { waterEffects } = usePreferences()
  const motionAllowed = useMotionAllowed()
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: px, height: px }} role="status" aria-label="Loading">
      {variant === 'idle' && waterEffects && motionAllowed && (
        <div className="pointer-events-none absolute" style={{ inset: -px * 0.4 }}>
          <Bubbles rise={px * 1.4} scale={px / 168} />
        </div>
      )}
      <PixelShield mode={variant} size={px} />
    </div>
  )
}

/** Centered loader for lazy-route Suspense fallbacks. */
export function RouteLoader() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center" aria-busy="true">
      <LogoLoader size="md" variant="loop" />
    </div>
  )
}
