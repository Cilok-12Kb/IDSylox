import { FileText } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ReportKindBadge } from '../components/ReportBadges'
import { formatBytes, formatWhen } from '../utils/format'
import { ClassDot, EmptyState, ErrorState, PageHeader, SeverityBadge, Skeleton } from '../components/ui'
import { SEVERITIES, SEVERITY_LABEL } from '../constants'
import { getReports } from '../services'
import type { Page, Severity } from '../types'
import type { ReportMetaItem, ReportQuery } from '../types/reports'

const ctl = 'min-h-11 glass-ctl px-3 text-fg'

export function ReportsPage() {
  const [q, setQ] = useState<ReportQuery>({ page: 1, pageSize: 20 })
  const [res, setRes] = useState<{ query: ReportQuery; data: Page<ReportMetaItem> } | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = useCallback((query: ReportQuery) => {
    getReports(query).then((data) => setRes({ query, data }), (e: Error) => setErr(e.message))
  }, [])
  useEffect(() => load(q), [q, load])

  const data = res?.query === q ? res.data : null
  const set = (patch: Partial<ReportQuery>) => setQ({ ...q, ...patch, page: 1 })

  return (
    <div className="space-y-4">
      <PageHeader icon={FileText} title="Reports" subtitle="Immutable PDF incident reports, one per version." />

      <div className="glass-1 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <input aria-label="Search" placeholder="Search incident, report or alert ID" className={ctl} value={q.search ?? ''} onChange={(e) => set({ search: e.target.value || undefined })} />
        <select aria-label="Severity" className={ctl} value={q.severity ?? ''} onChange={(e) => set({ severity: e.target.value || undefined })}>
          <option value="">All severities</option>
          {SEVERITIES.map((s) => <option key={s} value={s}>{SEVERITY_LABEL[s]}</option>)}
        </select>
        <select aria-label="Kind" className={ctl} value={q.aiGenerated === undefined ? '' : String(q.aiGenerated)} onChange={(e) => set({ aiGenerated: e.target.value === '' ? undefined : e.target.value === 'true' })}>
          <option value="">AI and template</option>
          <option value="true">AI-generated</option>
          <option value="false">Template</option>
        </select>
        <input aria-label="Class" placeholder="Predicted class" className={ctl} value={q.class ?? ''} onChange={(e) => set({ class: e.target.value || undefined })} />
      </div>

      {err ? (
        <ErrorState message={err} onRetry={() => { setErr(null); load(q) }} />
      ) : !data ? (
        <div className="space-y-2" aria-busy="true">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
      ) : data.items.length === 0 ? (
        <EmptyState title="No reports yet" hint="Open an alert, ask the assistant, then use “Create Incident Report”." />
      ) : (
        <>
          <ul className="space-y-2">
            {data.items.map((r) => (
              <li key={r.reportId}>
                <Link to={`/reports/${r.reportId}`} className="glass-1 flex flex-wrap items-center gap-x-4 gap-y-2 p-3 hover:bg-hover">
                  <span className="num font-medium">{r.incidentId} <span className="text-muted">v{r.version}</span></span>
                  <ClassDot attackClass={r.predictedClass as never} />
                  <SeverityBadge severity={r.severity as Severity} />
                  <ReportKindBadge r={r} />
                  <span className="num ml-auto text-xs text-fg-2">{formatWhen(r.createdAt)} · {formatBytes(r.sizeBytes)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <p className="num text-xs text-muted">{data.total} report(s)</p>
        </>
      )}
    </div>
  )
}
