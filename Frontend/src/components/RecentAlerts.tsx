import { ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { colors } from '../theme/tokens'
import type { Alert, Severity } from '../types'
import { ClassDot, SeverityBadge } from './ui'

const time = (iso: string) => new Date(iso).toISOString().slice(11, 19)

/** Row glow color per severity (the severity's own color; fades out in 1.5s via .row-new). */
const FLASH: Record<Severity, string> = {
  critical: colors.sev.critical.fg,
  high: colors.sev.high.fg,
  medium: colors.sev.medium.fg,
  low: colors.sev.low.fg,
}

export function RecentAlerts({ alerts, highlightId }: { alerts: Alert[]; highlightId?: string | null }) {
  const nav = useNavigate()
  if (alerts.length === 0) return <p className="py-8 text-center text-muted">No alerts yet.</p>
  return (
    <div className="-mx-5 overflow-x-auto">
      <table className="w-full min-w-[700px] text-left">
        <thead className="bg-panel text-xs uppercase text-muted">
          <tr className="border-b border-line">
            {['Time', 'Severity', 'Class', 'Source → Destination', 'Proto', 'Confidence'].map((h) => (
              <th key={h} className="px-3 py-2 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {alerts.map((a) => (
            <tr
              key={a.id}
              tabIndex={0}
              onClick={() => nav(`/alerts/${a.id}`)}
              onKeyDown={(e) => e.key === 'Enter' && nav(`/alerts/${a.id}`)}
              className={`cursor-pointer border-b border-line last:border-0 hover:bg-hover focus-visible:bg-hover focus-visible:outline-none ${a.id === highlightId ? 'row-new' : ''}`}
              style={a.id === highlightId ? ({ '--flash': FLASH[a.severity] } as React.CSSProperties) : undefined}
            >
              <td className="num px-3 py-2.5 text-fg-2">{time(a.timestamp)}</td>
              <td className="px-3 py-2.5"><SeverityBadge severity={a.severity} /></td>
              <td className="px-3 py-2.5"><ClassDot attackClass={a.attackClass} /></td>
              <td className="num px-3 py-2.5 text-fg-2">
                <span className="inline-flex items-center gap-1.5">
                  {a.srcIp}:{a.srcPort}
                  <ArrowRight size={12} className="text-muted" aria-hidden />
                  {a.dstIp}:{a.dstPort}
                </span>
              </td>
              <td className="num px-3 py-2.5">{a.protocol}</td>
              <td className="num px-3 py-2.5">{(a.confidence * 100).toFixed(1)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
