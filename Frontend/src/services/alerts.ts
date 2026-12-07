import type { Alert, AlertDetail, AlertQuery, AlertStatus, Page } from '../types'
import { SEVERITY_RANK } from '../constants'
import { featureVectorToValues } from '../constants/pixelMap'
import { alerts } from '../mocks/alerts'
import { buildAlertDetail } from '../mocks/alertDetail'
import { paginate, simulate } from './api'
import { USE_MOCK, request } from './http'

function mockAlerts(q: AlertQuery): Page<Alert> {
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
}

/** GET /alerts */
export const getAlerts = (q: AlertQuery = {}): Promise<Page<Alert>> =>
  USE_MOCK ? simulate(() => mockAlerts(q)) : request<Page<Alert>>('/alerts', { query: q })

/** Backend sends either `featureVector` (MODEL order + hash; replay) or `featureValues` (pixelMap order; mock). */
type AlertDetailResponse = Omit<AlertDetail, 'featureValues'> & {
  featureValues?: number[]
  featureVector?: number[]
  featureOrderHash?: string
}

export function toAlertDetail(r: AlertDetailResponse): AlertDetail {
  const { featureVector, featureOrderHash, featureValues, ...rest } = r
  if (!featureVector) return { ...rest, featureValues: featureValues ?? [] }
  const mapped = featureVectorToValues(featureVector, featureOrderHash ?? '')
  return { ...rest, featureValues: mapped.values, featureOrderMismatch: !mapped.ok }
}

/** GET /alerts/:id */
export const getAlertDetail = (id: string): Promise<AlertDetail> =>
  USE_MOCK
    ? simulate(() => {
        const d = buildAlertDetail(id)
        if (!d) throw new Error(`Alert ${id} not found`)
        return d
      })
    : request<AlertDetailResponse>(`/alerts/${encodeURIComponent(id)}`).then(toAlertDetail)

/** PATCH /alerts/:id */
export const updateAlertStatus = (id: string, status: AlertStatus): Promise<Alert> =>
  USE_MOCK
    ? simulate(() => {
        const a = alerts.find((x) => x.id === id)
        if (!a) throw new Error(`Alert ${id} not found`)
        a.status = status
        return { ...a }
      })
    : request<Alert>(`/alerts/${encodeURIComponent(id)}`, { method: 'PATCH', body: { status } })
