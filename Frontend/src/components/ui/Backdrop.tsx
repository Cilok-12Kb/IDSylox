/**
 * Ambient background behind all glass: radial lights + faint grid + noise.
 * Rendered once in MainLayout. Purely decorative (aria-hidden, no pointer events).
 */
export function Backdrop() {
  return (
    <div className="app-backdrop no-print" aria-hidden>
      <div className="app-glow app-glow-1" />
      <div className="app-glow app-glow-2" />
      <div className="app-glow app-glow-3" />
      <div className="app-glow app-tint-1" />
      <div className="app-glow app-tint-2" />
      <div className="app-grid" />
      <div className="app-noise" />
    </div>
  )
}
