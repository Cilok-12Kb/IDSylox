import type { AlertStatus, HostStatus, IncidentStatus } from '../types'

export const ALERT_STATUS_LABEL: Record<AlertStatus, string> = {
  new: 'New',
  investigating: 'Investigating',
  resolved: 'Resolved',
  false_positive: 'False Positive',
}

export const ALERT_STATUS_BADGE: Record<AlertStatus, string> = {
  new: 'bg-sev-low-bg text-sev-low-fg',
  investigating: 'bg-sev-medium-bg text-sev-medium-fg',
  resolved: 'bg-ok-bg text-ok-fg',
  false_positive: 'bg-line text-fg-2',
}

export const INCIDENT_STATUSES: readonly IncidentStatus[] = ['open', 'investigating', 'mitigated', 'closed']

export const INCIDENT_STATUS_LABEL: Record<IncidentStatus, string> = {
  open: 'Open',
  investigating: 'Investigating',
  mitigated: 'Mitigated',
  closed: 'Closed',
}

export const INCIDENT_STATUS_BADGE: Record<IncidentStatus, string> = {
  open: 'bg-sev-critical-bg text-sev-critical-fg',
  investigating: 'bg-sev-medium-bg text-sev-medium-fg',
  mitigated: 'bg-sev-low-bg text-sev-low-fg',
  closed: 'bg-ok-bg text-ok-fg',
}

export const HOST_STATUS_LABEL: Record<HostStatus, string> = {
  online: 'Online',
  offline: 'Offline',
  under_attack: 'Under attack',
}

export const HOST_STATUS_BADGE: Record<HostStatus, string> = {
  online: 'bg-ok-bg text-ok-fg',
  offline: 'bg-line text-fg-2',
  under_attack: 'bg-sev-critical-bg text-sev-critical-fg',
}
