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

export const getFlows = (q: FlowQuery = {}): Promise<Page<Flow>> =>
  simulate(() => {
    const term = q.search?.toLowerCase()
    const list = flows.filter(
      (f) =>
        (!q.predictedClass || f.predictedClass === q.predictedClass) &&
        (!term || `${f.srcIp} ${f.dstIp} ${f.dstPort} ${f.id}`.toLowerCase().includes(term)),
    )
    return paginate(list, q.page, q.pageSize)
  })


export const getIncidents = (q: IncidentQuery = {}): Promise<Incident[]> =>
  simulate(() =>
    incidents.filter(
      (i) =>
        (!q.status || i.status === q.status) &&
        (!q.severity || i.severity === q.severity) &&
        (!q.attackClass || i.attackClass === q.attackClass),
    ),
  )

export const getHosts = (): Promise<Host[]> => simulate(() => hosts)

export const getSensorStatus = (): Promise<SensorStatus> => simulate(() => sensor)

export const getCurrentUser = (): Promise<UserProfile> => simulate(() => currentUser)

export const getNotifications = (): Promise<NotificationItem[]> => simulate(() => notifications)


export { getDashboard, subscribeLive } from './live'

export * from './alerts'

export * from './assistant'
export * from './more'
export * from './search'
