import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ClassDot, EmptyState, ErrorState, SeverityBadge, Skeleton } from '../components/ui'
import { IncidentStatusBadge } from '../components/Badges'
import { INCIDENT_STATUS_LABEL, INCIDENT_STATUSES, SEVERITIES, SEVERITY_LABEL } from '../constants'
import { getIncidents } from '../services'
import type { Incident, IncidentQuery, IncidentStatus, Severity } from '../types'

const ctl = 'min-h-11 rounded-ctl border border-line bg-panel px-3 text-fg'
const time = (iso: string) => new Date(iso).toISOString().slice(0, 16).replace('T', ' ')

export function IncidentsPage() {
  const [q, setQ] = useState<IncidentQuery>({})
  const [res, setRes] = useState<{ query: IncidentQuery; items: Incident[] } | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = useCallback((query: IncidentQuery) => {
    getIncidents(query).then((items) => setRes({ query, items }), (e: Error) => setErr(e.message))
  }, [])
  useEffect(() => load(q), [q, load])

  const items = res?.query === q ? res.items : null

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Incidents</h1>
        <p className="text-muted">Correlated alerts and saved AI incident reports.</p>
      </div>

      <div className="card grid gap-3 p-4 sm:grid-cols-3">
        <select aria-label="Status" className={ctl} value={q.status ?? ''} onChange={(e) => setQ({ ...q, status: (e.target.value || undefined) as IncidentStatus | undefined })}>
          <option value="">All statuses</option>
          {INCIDENT_STATUSES.map((s) => <option key={s} value={s}>{INCIDENT_STATUS_LABEL[s]}</option>)}
        </select>
        <select aria-label="Severity" className={ctl} value={q.severity ?? ''} onChange={(e) => setQ({ ...q, severity: (e.target.value || undefined) as Severity | undefined })}>
          <option value="">All severities</option>
          {SEVERITIES.map((s) => <option key={s} value={s}>{SEVERITY_LABEL[s]}</option>)}
        </select>
      </div>

      {err ? (
        <ErrorState message={err} onRetry={() => { setErr(null); load(q) }} />
      ) : !items ? (
        <div className="space-y-2" aria-busy="true">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
      ) : items.length === 0 ? (
        <EmptyState title="No incidents match these filters" hint="Incidents appear when alerts are correlated or an AI report is saved." />
      ) : (
        <>
          <div className="card hidden overflow-x-auto md:block">
            <table className="w-full min-w-[820px] text-left">
              <thead className="text-xs uppercase text-muted">
                <tr className="border-b border-line">
                  {['ID', 'Severity', 'Class', 'Source → Target', 'Alerts', 'Started (UTC)', 'Status'].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.id} className="border-b border-line last:border-0 hover:bg-panel">
                    <td className="px-4 py-2.5"><Link to={`/incidents/${i.id}`} className="num text-accent hover:underline">{i.id}</Link>{i.source === 'ai_report' && <span className="ml-2 rounded-full bg-sev-low-bg px-2 py-0.5 text-[10px] text-sev-low-fg">AI</span>}</td>
                    <td className="px-4 py-2.5"><SeverityBadge severity={i.severity} /></td>
                    <td className="px-4 py-2.5"><ClassDot attackClass={i.attackClass} /></td>
                    <td className="num px-4 py-2.5 text-fg-2">{i.srcIp} → {i.dstIp}</td>
                    <td className="num px-4 py-2.5">{i.alertCount}</td>
                    <td className="num px-4 py-2.5 text-fg-2">{time(i.startedAt)}</td>
                    <td className="px-4 py-2.5"><IncidentStatusBadge status={i.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="space-y-2 md:hidden">
            {items.map((i) => (
              <li key={i.id}>
                <Link to={`/incidents/${i.id}`} className="card block space-y-2 p-3">
                  <div className="flex items-center justify-between gap-2"><SeverityBadge severity={i.severity} /><IncidentStatusBadge status={i.status} /></div>
                  <p className="font-medium"><ClassDot attackClass={i.attackClass} /></p>
                  <p className="num break-all text-xs text-fg-2">{i.id} · {i.srcIp} → {i.dstIp}</p>
                  <p className="num text-xs text-muted">{time(i.startedAt)} · {i.alertCount} alerts</p>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
