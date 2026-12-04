import { Search } from 'lucide-react'
import { ALERT_STATUSES, ATTACK_CLASSES, type AlertQuery, type Severity } from '../types'
import { ALERT_STATUS_LABEL, SEVERITIES, SEVERITY_LABEL } from '../constants'

const RANGES = [
  { label: 'All time', ms: 0 },
  { label: 'Last 1 hour', ms: 3600_000 },
  { label: 'Last 6 hours', ms: 6 * 3600_000 },
  { label: 'Last 24 hours', ms: 24 * 3600_000 },
]
const ctl = 'min-h-11 rounded-ctl border border-line bg-panel px-3 text-fg placeholder:text-muted'

interface Props {
  q: AlertQuery
  search: string
  ip: string
  onSearch: (v: string) => void
  onIp: (v: string) => void
  onPatch: (p: Partial<AlertQuery>) => void
}

export function AlertFilters({ q, search, ip, onSearch, onIp, onPatch }: Props) {
  return (
    <div className="card grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
      <label className="relative sm:col-span-2">
        <span className="sr-only">Search alerts</span>
        <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
        <input className={`${ctl} w-full pl-9`} placeholder="Search id, IP, port, class…" value={search} onChange={(e) => onSearch(e.target.value)} />
      </label>
      <input aria-label="Filter by IP" className={`${ctl} num`} placeholder="IP address" value={ip} onChange={(e) => onIp(e.target.value)} />
      <select aria-label="Severity" className={ctl} value={q.severity ?? ''} onChange={(e) => onPatch({ severity: (e.target.value || undefined) as Severity | undefined })}>
        <option value="">All severities</option>
        {SEVERITIES.map((s) => <option key={s} value={s}>{SEVERITY_LABEL[s]}</option>)}
      </select>
      <select aria-label="Attack class" className={ctl} value={q.attackClass ?? ''} onChange={(e) => onPatch({ attackClass: (e.target.value || undefined) as AlertQuery['attackClass'] })}>
        <option value="">All classes</option>
        {ATTACK_CLASSES.filter((c) => c !== 'Benign').map((c) => <option key={c}>{c}</option>)}
      </select>
      <select aria-label="Status" className={ctl} value={q.status ?? ''} onChange={(e) => onPatch({ status: (e.target.value || undefined) as AlertQuery['status'] })}>
        <option value="">All statuses</option>
        {ALERT_STATUSES.map((s) => <option key={s} value={s}>{ALERT_STATUS_LABEL[s]}</option>)}
      </select>
      <select aria-label="Time range" className={`${ctl} lg:col-span-2 xl:col-span-1`} value={q.sinceMs ?? 0} onChange={(e) => onPatch({ sinceMs: Number(e.target.value) || undefined })}>
        {RANGES.map((r) => <option key={r.label} value={r.ms}>{r.label}</option>)}
      </select>
    </div>
  )
}
