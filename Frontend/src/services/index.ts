import type {
  Flow,
  FlowQuery,
  Host,
  Incident,
  IncidentQuery,
  NotificationItem,
  Page,
  SensorStatus,
  UserProfile,
} from '../types'
import { incidents } from '../mocks/alerts'
import { currentUser, notifications, sensor } from '../mocks/detail'
import { flows } from '../mocks/flows'
import { hosts } from '../mocks/infra'
import { paginate, simulate } from './api'
import { USE_MOCK, request } from './http'

/** GET /flows */
export const getFlows = (q: FlowQuery = {}): Promise<Page<Flow>> =>
  USE_MOCK
    ? simulate(() => {
        const term = q.search?.toLowerCase()
        const list = flows.filter(
          (f) =>
            (!q.predictedClass || f.predictedClass === q.predictedClass) &&
            (!term || `${f.srcIp} ${f.dstIp} ${f.dstPort} ${f.id}`.toLowerCase().includes(term)),
        )
        return paginate(list, q.page, q.pageSize)
      })
    : request<Page<Flow>>('/flows', { query: q })

/** GET /incidents */
export const getIncidents = (q: IncidentQuery = {}): Promise<Incident[]> =>
  USE_MOCK
    ? simulate(() =>
        incidents.filter(
          (i) =>
            (!q.status || i.status === q.status) &&
            (!q.severity || i.severity === q.severity) &&
            (!q.attackClass || i.attackClass === q.attackClass),
        ),
      )
    : request<Incident[]>('/incidents', { query: q })

/** GET /hosts */
export const getHosts = (): Promise<Host[]> => (USE_MOCK ? simulate(() => hosts) : request<Host[]>('/hosts'))

/** GET /sensor/status */
export const getSensorStatus = (): Promise<SensorStatus> =>
  USE_MOCK ? simulate(() => sensor) : request<SensorStatus>('/sensor/status')

/** Derived from GET /auth/me in API mode (there is no separate endpoint). */
export const getCurrentUser = (): Promise<UserProfile> =>
  USE_MOCK
    ? simulate(() => currentUser)
    : request<UserProfile>('/auth/me').then(({ name, email, role }) => ({ name, email, role }))

/** GET /notifications */
export const getNotifications = (): Promise<NotificationItem[]> =>
  USE_MOCK ? simulate(() => notifications) : request<NotificationItem[]>('/notifications')

export { getDashboard, subscribeLive } from './live'
export { useLiveStatus } from './liveStatus'
export type { LiveStatus } from './liveStatus'
export * from './alerts'
export * from './assistant'
export * from './reports'
export * from './more'
export * from './search'
