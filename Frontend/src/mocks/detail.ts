import type { NotificationItem, SensorStatus, UserProfile } from '../types'
import { incidents } from './alerts'
import { NOW, iso } from './random'

export const sensor: SensorStatus = {
  state: 'live',
  name: 'sensor-lab-01',
  lastFlowAt: iso(NOW),
}

export const currentUser: UserProfile = {
  name: 'Demo Analyst',
  email: 'analyst@idsylox.local',
  role: 'admin',
}

export const notifications: NotificationItem[] = incidents.slice(0, 5).map((inc, i) => ({
  id: `ntf-${i + 1}`,
  title: `${inc.id}: ${inc.attackClass} from ${inc.srcIp}`,
  severity: inc.severity,
  timestamp: inc.startedAt,
  read: i > 1,
}))
