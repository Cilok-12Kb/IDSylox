import { FileText } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ReportKindBadge } from './ReportBadges'
import { formatBytes, formatWhen } from '../utils/format'
import { Card } from './ui'
import { getReports } from '../services'
import type { ReportMetaItem } from '../types/reports'

/** Incident Detail: PDF report versions of this incident, newest first, each linking to /reports/:id. */
export function IncidentReports({ incidentId }: { incidentId: string }) {
  const [state, setState] = useState<{ id: string; items: ReportMetaItem[] } | null>(null)

  useEffect(() => {
    let off = false
    getReports({ incidentId, pageSize: 50 }).then(
      (p) => !off && setState({ id: incidentId, items: p.items }),
      () => !off && setState({ id: incidentId, items: [] }),
    )
    return () => {
      off = true
    }
  }, [incidentId])

  const items = state?.id === incidentId ? state.items : null
  return (
    <Card title={`PDF reports${items ? ` (${items.length})` : ''}`}>
      {!items ? (
        <p className="text-muted" aria-busy="true">Loading…</p>
      ) : items.length === 0 ? (
        <p className="text-muted">No PDF report yet. Use “Create Incident Report” in the AI assistant.</p>
      ) : (
        <ul className="space-y-1">
          {items.map((r) => (
            <li key={r.reportId}>
              <Link to={`/reports/${r.reportId}`} className="flex min-h-11 flex-wrap items-center gap-3 rounded-ctl px-3 text-sm hover:bg-hover">
                <FileText size={16} aria-hidden />
                <span className="num font-medium">v{r.version}</span>
                <ReportKindBadge r={r} />
                <span className="num ml-auto text-xs text-fg-2">{formatWhen(r.createdAt)} · {formatBytes(r.sizeBytes)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
