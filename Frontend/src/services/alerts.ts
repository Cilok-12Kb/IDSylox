import type {
  Alert,
  AlertDetail,
  AlertQuery,
  AlertStatus,
  Page,
} from '../types'
import { SEVERITY_RANK } from '../constants'
import { alerts } from '../mocks/alerts'
import { buildAlertDetail } from '../mocks/alertDetail'
import { paginate, simulate } from './api'


export const getAlerts = (q: AlertQuery = {}): Promise<Page<Alert>> =>
  simulate(() => {
    const term = q.search?.trim().toLowerCase()
    const ip = q.ip?.trim()
    const cutoff = q.sinceMs ? Date.now() - q.sinceMs : 0
    const list = alerts.filter(
      (a) =>
        (!q.severity || a.severity === q.severity) &&
        (!q.attackClass || a.attackClass === q.attackClass) &&
        (!q.status || a.status === q.status) &&
        (!ip || a.srcIp.includes(ip) || a.dstIp.includes(ip)) &&
        (!cutoff || Date.parse(a.timestamp) >= cutoff) &&
        (!term ||
          `${a.id} ${a.srcIp} ${a.dstIp} ${a.srcPort} ${a.dstPort} ${a.attackClass} ${a.protocol}`
            .toLowerCase()
            .includes(term)),
    )
    const dir = q.sortDir === 'asc' ? 1 : -1
    const key = q.sortBy ?? 'timestamp'
    const sorted = [...list].sort((a, b) => {
      switch (key) {
        case 'severity':
          return (SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]) * dir
        case 'confidence':
          return (a.confidence - b.confidence) * dir
        case 'attackClass':
          return a.attackClass.localeCompare(b.attackClass) * dir
        case 'status':
          return a.status.localeCompare(b.status) * dir
        default:
          return a.timestamp.localeCompare(b.timestamp) * dir
      }
    })
    return paginate(sorted, q.page, q.pageSize)
  })

export const getAlertDetail = (id: string): Promise<AlertDetail> =>
  simulate(() => {
    const d = buildAlertDetail(id)
    if (!d) throw new Error(`Alert ${id} not found`)
    return d
  })

/** Later: PATCH /api/v1/alerts/:id. Mutates the in-memory mock store for now. */
export const updateAlertStatus = (id: string, status: AlertStatus): Promise<Alert> =>
  simulate(() => {
    const a = alerts.find((x) => x.id === id)
    if (!a) throw new Error(`Alert ${id} not found`)
    a.status = status
    return { ...a }
  })

