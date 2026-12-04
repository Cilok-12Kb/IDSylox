import { Link } from 'react-router-dom'
import type { Flow, NetflowFeature } from '../types'
import { ClassDot } from './ui'

export function FeatureTable({ features }: { features: NetflowFeature[] }) {
  return (
    <div className="max-h-96 overflow-auto">
      <table className="w-full text-left">
        <thead className="sticky top-0 bg-surface bg-panel text-xs uppercase text-muted">
          <tr className="border-b border-line">
            <th className="py-2 pr-3 font-medium">Feature</th>
            <th className="py-2 text-right font-medium">Value</th>
          </tr>
        </thead>
        <tbody className="font-mono text-xs">
          {features.map((f) => (
            <tr key={f.name} className="border-b border-line last:border-0">
              <td className="break-all py-1.5 pr-3 text-fg-2">{f.name}</td>
              <td className="py-1.5 text-right tabular-nums">{String(f.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const hms = (iso: string) => new Date(iso).toISOString().slice(11, 19)

/** Other flows from the same source IP, newest first. */
export function SourceTimeline({ srcIp, flows, currentId }: { srcIp: string; flows: Flow[]; currentId: string }) {
  if (flows.length === 0) return <p className="text-muted">No other flows from {srcIp}.</p>
  return (
    <ol className="relative space-y-3 border-l border-line pl-4" aria-label={`Other flows from ${srcIp}`}>
      {flows.map((f) => (
        <li key={f.id} className="relative">
          <span
            className={`absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-surface ${f.id === currentId ? 'bg-accent' : f.predictedClass === 'Benign' ? 'bg-ok-fg' : 'bg-sev-high-fg'}`}
            aria-hidden
          />
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5">
            <span className="num text-fg-2">{hms(f.timestamp)}</span>
            <ClassDot attackClass={f.predictedClass} />
          </div>
          <p className="num text-xs text-muted">
            → {f.dstIp}:{f.dstPort} · {f.protocol} · {(f.confidence * 100).toFixed(1)}%
          </p>
        </li>
      ))}
    </ol>
  )
}

export function BackLink() {
  return <Link to="/alerts" className="inline-flex min-h-11 items-center text-fg hover:underline">← Back to alerts</Link>
}
