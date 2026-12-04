import { useMotionAllowed, usePreferences } from '../../theme/usePreferences'
import { AmbientBubbles } from './AmbientBubbles'

/**
 * Ambient background behind all glass: radial lights + faint grid + noise + glass bubbles.
 * Rendered once in MainLayout. Purely decorative (aria-hidden, no pointer events).
 * With "Efek gelembung & air" OFF the bubble canvas is not rendered at all (not just hidden).
 * With reduced motion the bubbles are drawn once as a still frame.
 */
export function Backdrop() {
  const { waterEffects, solidSurfaces } = usePreferences()
  const motionAllowed = useMotionAllowed()
  return (
    <div className="app-backdrop no-print" aria-hidden>
      <div className="app-glow app-glow-1" />
      <div className="app-glow app-glow-2" />
      <div className="app-glow app-glow-3" />
      <div className="app-glow app-tint-1" />
      <div className="app-glow app-tint-2" />
      <div className="app-grid" />
      {waterEffects && !solidSurfaces && <AmbientBubbles still={!motionAllowed} />}
      <div className="app-noise" />
    </div>
  )
}
