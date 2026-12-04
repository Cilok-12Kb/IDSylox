import type { Alert, Incident } from '../types'
import { flows } from './flows'
import { MITRE, SEVERITY_BY_CLASS, type AttackOnly } from './lab'
import { weighted } from './random'

function buildAlerts(count: number): Alert[] {
  return flows
    .filter((f) => f.predictedClass !== 'Benign')
    .slice(0, count)
    .map((f, i) => {
      const cls = f.predictedClass as AttackOnly
      return {
        id: `alert-${String(i + 1).padStart(4, '0')}`,
        flowId: f.id,
        timestamp: f.timestamp,
        srcIp: f.srcIp,
        dstIp: f.dstIp,
        srcPort: f.srcPort,
        dstPort: f.dstPort,
        protocol: f.protocol,
        attackClass: cls,
        severity: SEVERITY_BY_CLASS[cls],
        confidence: f.confidence,
        status: weighted(['new', 'investigating', 'resolved', 'false_positive'] as const, [45, 25, 20, 10]),
        incidentId: null,
      }
    })
}

export const alerts: Alert[] = buildAlerts(60)

/** Correlate alerts by (class, src, dst) within a 15-minute window into incidents. */
function buildIncidents(source: Alert[]): Incident[] {
  const WINDOW = 15 * 60_000
  const sorted = [...source].sort((a, b) => a.timestamp.localeCompare(b.timestamp))
  const groups: Alert[][] = []
  for (const a of sorted) {
    const g = groups.find((grp) => {
      const last = grp[grp.length - 1]
      return (
        last.attackClass === a.attackClass &&
        last.srcIp === a.srcIp &&
        last.dstIp === a.dstIp &&
        Date.parse(a.timestamp) - Date.parse(last.timestamp) <= WINDOW
      )
    })
    if (g) g.push(a)
    else groups.push([a])
  }
  const statuses = ['open', 'investigating', 'mitigated', 'closed'] as const
  return groups
    .map((g, i): Incident => {
      const first = g[0]
      const id = `INC-${String(i + 1).padStart(4, '0')}`
      g.forEach((a) => {
        a.incidentId = id
      })
      return {
        id,
        title: `${first.attackClass} activity from ${first.srcIp} against ${first.dstIp}`,
        attackClass: first.attackClass,
        severity: first.severity,
        status: weighted(statuses, [35, 30, 20, 15]),
        srcIp: first.srcIp,
        dstIp: first.dstIp,
        startedAt: first.timestamp,
        endedAt: g[g.length - 1].timestamp,
        alertIds: g.map((a) => a.id),
        alertCount: g.length,
        mitre: MITRE[first.attackClass],
        summary: `${g.length} correlated alert(s) classified as ${first.attackClass} targeting ${first.dstIp}.`,
      }
    })
    .sort((a, b) => b.startedAt.localeCompare(a.startedAt))
}

export const incidents: Incident[] = buildIncidents(alerts)
