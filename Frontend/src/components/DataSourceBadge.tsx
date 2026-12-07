import { Database } from 'lucide-react'
import { useAsync } from '../hooks/useAsync'
import { getHealth } from '../services'

/** Topbar badge: where the live data comes from. The label for replay is given by the backend. */
export function DataSourceBadge() {
  const { data } = useAsync(getHealth)
  if (!data) return null
  const replay = data.liveSource === 'replay'
  const label = replay ? (data.liveSourceInfo?.label ?? 'Replay') : 'Mock data'
  const note = replay && data.liveSourceInfo
    ? `${data.liveSourceInfo.rows.toLocaleString()} flows from ${data.liveSourceInfo.file}${data.liveSourceInfo.fallback ? ' (fallback sample)' : ''}`
    : 'Simulated data, not real model predictions'
  const loading = data.model !== 'ready'
  return (
    <span
      role="status"
      title={note}
      aria-label={`Data source: ${label}${loading ? ', model ' + data.model : ''}`}
      className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${replay && !loading ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}
    >
      <Database size={12} aria-hidden />
      {/* <sm: short text; sm–lg: icon only (topbar is full at 768px); lg–xl: short text; xl+: full label */}
      <span className="hidden xl:inline">{loading ? `Model ${data.model}` : label}</span>
      <span className="sm:hidden lg:inline xl:hidden">{replay ? 'Replay' : 'Mock'}</span>
    </span>
  )
}
