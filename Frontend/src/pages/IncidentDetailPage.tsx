import { Printer } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AiReportBadge } from '../components/AiReportBadge'
import { IncidentStatusBadge } from '../components/Badges'
import { IncidentReports } from '../components/IncidentReports'
import { INCIDENT_STATUS_LABEL, INCIDENT_STATUSES } from '../constants'
import { Markdown } from '../components/Markdown'
import { Card, ClassDot, ErrorState, SeverityBadge, Skeleton, PageHeader } from '../components/ui'
import { getIncidentDetail, updateIncidentStatus } from '../services'
import type { IncidentDetail, IncidentStatus } from '../types'

const ts = (iso: string) => new Date(iso).toISOString().replace('T', ' ').slice(0, 19) + ' UTC'

export function IncidentDetailPage() {
  const { id = '' } = useParams()
  const [res, setRes] = useState<{ id: string; data: IncidentDetail } | null>(null)
  const [err, setErr] = useState<{ id: string; message: string } | null>(null)

  const load = useCallback(() => {
    getIncidentDetail(id).then(
      (data) => setRes({ id, data }),
      (e: Error) => setErr({ id, message: e.message }),
    )
  }, [id])
  useEffect(load, [load])

  const data = res?.id === id ? res.data : null
  const failed = err?.id === id ? err : null

  const setStatus = async (s: IncidentStatus) => {
    const inc = await updateIncidentStatus(id, s)
    setRes((r) => (r ? { ...r, data: { ...r.data, incident: inc } } : r))
  }

  if (failed) {
    return (
      <div className="space-y-4">
        <Link to="/incidents" className="inline-flex min-h-11 items-center text-fg hover:underline">← Back to incidents</Link>
        <ErrorState message={failed.message} onRetry={() => { setErr(null); load() }} />
      </div>
    )
  }
  if (!data) return <div className="space-y-4" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-64" /></div>

  const { incident: i, alerts } = data
  return (
    <article className="space-y-5 print-area">
      <PageHeader crumbs={[{ label: 'Incidents', to: '/incidents' }, { label: i.id }]} title="Incident detail" subtitle={`${i.attackClass} · ${i.id}`} />

      <header className="glass-1 flex flex-col gap-4 p-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <p className="print-only text-xs">IDSylox — Incident Report</p>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-display text-2xl font-semibold"><ClassDot attackClass={i.attackClass} /></h2>
            <SeverityBadge severity={i.severity} />
            <IncidentStatusBadge status={i.status} />
          </div>
          <p className="num text-fg-2">{i.id}{i.source === 'ai_report' && ' · AI-generated, pending analyst review'}</p>
          <p className="max-w-prose text-fg-2">{i.title}</p>
          <p className="num text-muted">{ts(i.startedAt)} → {ts(i.endedAt)}</p>
          <p className="num text-muted">{i.srcIp} → {i.dstIp}</p>
        </div>
        <div className="no-print flex flex-wrap items-center gap-3">
          <select aria-label="Incident status" value={i.status} onChange={(e) => void setStatus(e.target.value as IncidentStatus)} className="min-h-11 glass-ctl px-3">
            {INCIDENT_STATUSES.map((s) => <option key={s} value={s}>{INCIDENT_STATUS_LABEL[s]}</option>)}
          </select>
          <button type="button" onClick={() => window.print()} className="btn-primary flex min-h-11 items-center gap-2 rounded-ctl px-4 font-medium">
            <Printer size={16} aria-hidden />Export PDF
          </button>
        </div>
      </header>

      <Card title="Summary"><p>{i.summary}</p></Card>

      {i.mitre.length > 0 && (
        <Card title="MITRE ATT&CK">
          <ul className="flex flex-wrap gap-2">
            {i.mitre.map((m) => (
              <li key={m.id}>
                <a href={`https://attack.mitre.org/techniques/${m.id}/`} target="_blank" rel="noreferrer noopener" className="inline-flex min-h-11 items-center gap-2 glass-ctl px-3 hover:bg-hover">
                  <span className="num text-fg">{m.id}</span><span className="text-fg-2">{m.name}</span>
                </a>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {i.report && (
        <Card title="AI report">
          <div className="space-y-3">
            <AiReportBadge incident={i} />
            <Markdown source={i.report} />
          </div>
        </Card>
      )}

      <IncidentReports incidentId={i.id} />

      <Card title={`Alerts (${alerts.length})`}>
        <div className="-mx-5 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="bg-panel text-xs uppercase text-muted">
              <tr className="border-b border-line">{['Alert', 'Time (UTC)', 'Source → Destination', 'Proto', 'Conf.'].map((h) => <th key={h} className="px-4 py-2 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody>
              {alerts.map((a) => (
                <tr key={a.id} className="border-b border-line last:border-0">
                  <td className="px-4 py-2"><Link to={`/alerts/${a.id}`} className="num text-fg hover:underline">{a.id}</Link></td>
                  <td className="num px-4 py-2 text-fg-2">{a.timestamp.slice(11, 19)}</td>
                  <td className="num px-4 py-2 text-fg-2">{a.srcIp}:{a.srcPort} → {a.dstIp}:{a.dstPort}</td>
                  <td className="num px-4 py-2">{a.protocol}</td>
                  <td className="num px-4 py-2">{(a.confidence * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <p className="print-only text-xs">Report period ends {ts(i.endedAt)}. Mock data for demonstration.</p>
    </article>
  )
}
