import { TriangleAlert } from 'lucide-react'
import type { AlertDetail } from '../types'
import { ClassDot } from './ui'

/** "Ground truth (replay): X" next to the model's prediction, so model mistakes are visible. */
export function GroundTruthLine({ detail }: { detail: AlertDetail }) {
  if (!detail.groundTruth) return null
  const match = detail.groundTruth === detail.prediction.predictedClass
  return (
    <p className="num flex flex-wrap items-center gap-x-2 text-fg-2" data-testid="ground-truth">
      <span>Ground truth (replay): <ClassDot attackClass={detail.groundTruth} /></span>
      <span className={match ? 'text-ok-fg' : 'text-flagged-fg'}>{match ? '✓ model agrees' : '✗ model disagrees'}</span>
    </p>
  )
}

/** Pipeline warnings (unknown category, fallback median...). Renders nothing when there are none. */
export function PipelineWarnings({ warnings }: { warnings?: string[] }) {
  if (!warnings?.length) return null
  return (
    <div role="alert" className="glass-1 flex items-start gap-3 p-4 text-flagged-fg">
      <TriangleAlert size={18} className="mt-0.5 shrink-0" aria-hidden />
      <div className="space-y-1">
        <p className="font-medium">Pipeline warnings</p>
        <ul className="num list-inside list-disc text-xs">
          {warnings.map((w) => <li key={w}>{w}</li>)}
        </ul>
      </div>
    </div>
  )
}

export function HashMismatchWarning() {
  return (
    <div role="alert" className="glass-1 flex items-start gap-3 p-4 text-flagged-fg">
      <TriangleAlert size={18} className="mt-0.5 shrink-0" aria-hidden />
      <p>
        Feature order mismatch: the backend&apos;s feature order differs from <span className="num">pixelMap.json</span>.
        The image is not drawn to avoid showing wrong pixels. Run <span className="num">npm run build:pixelmap</span>.
      </p>
    </div>
  )
}

/** Heuristic summary. Explicitly NOT a model explanation (no Grad-CAM yet). */
export function HeuristicContributions({ detail }: { detail: AlertDetail }) {
  const ex = detail.explanation
  if (!ex) return null
  return (
    <div className="space-y-4">
      <p className="inline-flex rounded-full bg-flagged-bg px-2.5 py-0.5 text-xs font-medium text-flagged-fg">
        {ex.label}: not a model explanation
      </p>
      <div>
        <p className="t-label mb-1">Top numeric features (|value − 0.5| × importance gain)</p>
        <ol className="space-y-1">
          {ex.topContributions.map((c) => (
            <li key={c.feature} className="flex items-baseline justify-between gap-3">
              <span className="num break-all text-fg-2">{c.feature}</span>
              <span className="num text-xs text-muted">value {c.value.toFixed(3)} · score {c.score.toExponential(2)}</span>
            </li>
          ))}
        </ol>
      </div>
      <div>
        <p className="t-label mb-1">Active categorical features</p>
        {ex.activeCategorical.length === 0 ? (
          <p className="text-muted">None among the important tier.</p>
        ) : (
          <ul className="flex flex-wrap gap-1.5">
            {ex.activeCategorical.map((n) => (
              <li key={n} className="num rounded-full bg-active px-2 py-0.5 text-xs text-fg-2">{n}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
