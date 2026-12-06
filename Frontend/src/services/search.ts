import type { Alert, Incident } from '../types'
import { alerts, incidents } from '../mocks/alerts'
import { hosts } from '../mocks/infra'
import { simulate } from './api'
import { USE_MOCK, request } from './http'

export interface IpHit {
  ip: string
  alerts: number
  label?: string
}

export interface SearchResults {
  alerts: Alert[]
  incidents: Incident[]
  ips: IpHit[]
}

function mockSearch(query: string): SearchResults {
  const q = query.trim().toLowerCase()
  if (!q) return { alerts: [], incidents: [], ips: [] }

  const counts = new Map<string, number>()
  alerts.forEach((a) => {
    counts.set(a.srcIp, (counts.get(a.srcIp) ?? 0) + 1)
    counts.set(a.dstIp, (counts.get(a.dstIp) ?? 0) + 1)
  })
  hosts.forEach((h) => counts.set(h.ip, counts.get(h.ip) ?? 0))
  const names = new Map(hosts.map((h) => [h.ip, h.hostname]))

  return {
    alerts: alerts
      .filter((a) => `${a.id} ${a.srcIp} ${a.dstIp} ${a.attackClass} ${a.dstPort}`.toLowerCase().includes(q))
      .slice(0, 6),
    incidents: incidents
      .filter((i) => `${i.id} ${i.title} ${i.attackClass}`.toLowerCase().includes(q))
      .slice(0, 4),
    ips: [...counts.entries()]
      .filter(([ip]) => ip.includes(q) || (names.get(ip) ?? '').toLowerCase().includes(q))
      .map(([ip, n]) => ({ ip, alerts: n, label: names.get(ip) }))
      .sort((a, b) => b.alerts - a.alerts)
      .slice(0, 5),
  }
}

/** GET /search?q= */
export const searchAll = (query: string): Promise<SearchResults> =>
  USE_MOCK ? simulate(() => mockSearch(query)) : request<SearchResults>('/search', { query: { q: query } })
