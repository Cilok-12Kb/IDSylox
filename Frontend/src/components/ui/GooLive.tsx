import { useId } from 'react'
import { effects } from '../../theme/effects'
import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'

const G = effects.goo

/**
 * "Live" indicator: 3 small blobs that merge and split (SVG gooey filter = blur + color matrix).
 * The filter is applied ONLY to this ~28px element. Static dots when motion/water effects are off.
 * Blobs are an indicator glyph, so they use the status color (currentColor), never the accent.
 */
export function GooLive({ className = '' }: { className?: string }) {
  const id = useId().replace(/:/g, '')
  const { waterEffects } = usePreferences()
  const motionAllowed = useMotionAllowed()
  const animated = waterEffects && motionAllowed
  const dur = `${G.loopMs}ms`
  return (
    <span className={`relative inline-block h-3.5 w-7 ${className}`} aria-hidden>
      <svg width="0" height="0" className="absolute">
        <filter id={`${id}-goo`}>
          <feGaussianBlur in="SourceGraphic" stdDeviation={G.blur} result="b" />
          <feColorMatrix in="b" mode="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7" />
        </filter>
      </svg>
      <span className="absolute inset-0" style={{ filter: animated ? `url(#${id}-goo)` : undefined }}>
        <span className="absolute left-1 top-1/2 h-2 w-2 -translate-y-1/2 rounded-full bg-current" style={animated ? { animation: `goo-orbit ${dur} ease-in-out infinite`, ['--gx' as string]: '10px' } : undefined} />
        <span className="absolute left-3 top-1/2 h-2.5 w-2.5 -translate-y-1/2 rounded-full bg-current" />
        <span className="absolute left-5 top-1/2 h-2 w-2 -translate-y-1/2 rounded-full bg-current" style={animated ? { animation: `goo-orbit ${dur} ease-in-out -2100ms infinite`, ['--gx' as string]: '-10px' } : undefined} />
      </span>
    </span>
  )
}
