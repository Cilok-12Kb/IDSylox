import {
  ALERT_STATUS_BADGE,
  ALERT_STATUS_LABEL,
  HOST_STATUS_BADGE,
  HOST_STATUS_LABEL,
  INCIDENT_STATUS_BADGE,
  INCIDENT_STATUS_LABEL,
} from '../constants'
import { ALERT_STATUSES, type AlertStatus, type HostStatus, type IncidentStatus } from '../types'

const pill = 'inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium'

export const AlertStatusBadge = ({ status }: { status: AlertStatus }) => (
  <span className={`${pill} ${ALERT_STATUS_BADGE[status]}`}>{ALERT_STATUS_LABEL[status]}</span>
)

export const IncidentStatusBadge = ({ status }: { status: IncidentStatus }) => (
  <span className={`${pill} ${INCIDENT_STATUS_BADGE[status]}`}>{INCIDENT_STATUS_LABEL[status]}</span>
)

export const HostStatusBadge = ({ status }: { status: HostStatus }) => (
  <span className={`${pill} ${HOST_STATUS_BADGE[status]}`}>{HOST_STATUS_LABEL[status]}</span>
)

export function AlertStatusSelect({
  value,
  onChange,
  disabled,
}: {
  value: AlertStatus
  onChange: (s: AlertStatus) => void
  disabled?: boolean
}) {
  return (
    <select
      aria-label="Alert status"
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as AlertStatus)}
      className="min-h-11 rounded-ctl border border-line bg-panel px-3 text-fg disabled:opacity-60"
    >
      {ALERT_STATUSES.map((s) => (
        <option key={s} value={s}>{ALERT_STATUS_LABEL[s]}</option>
      ))}
    </select>
  )
}
