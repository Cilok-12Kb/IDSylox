import { ArrowDown, ArrowUp } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { Alert, AlertQuery, AlertSortKey } from '../types'
import { AlertStatusBadge } from './Badges'
import { ClassDot, SeverityBadge } from './ui'

const time = (iso: string) => new Date(iso).toISOString().slice(0, 19).replace('T', ' ')

function SortHeader({ label, k, q, onSort }: { label: string; k: AlertSortKey; q: AlertQuery; onSort: (k: AlertSortKey) => void }) {
  const active = (q.sortBy ?? 'timestamp') === k
  return (
    <th className="px-4 font-medium" aria-sort={active ? (q.sortDir === 'asc' ? 'ascending' : 'descending') : 'none'}>
      <button type="button" onClick={() => onSort(k)} className="flex min-h-11 items-center gap-1 uppercase">
        {label}
        {active && (q.sortDir === 'asc' ? <ArrowUp size={12} aria-hidden /> : <ArrowDown size={12} aria-hidden />)}
      </button>
    </th>
  )
}

export function AlertsTable({ items, q, onSort }: { items: Alert[]; q: AlertQuery; onSort: (k: AlertSortKey) => void }) {
  const nav = useNavigate()
  const open = (id: string) => nav(`/alerts/${id}`)
  return (
    <>
      <div className="glass-1 hidden overflow-x-auto md:block">
        <table className="w-full min-w-[900px] text-left">
          <thead className="bg-panel text-xs text-muted">
            <tr className="border-b border-line">
              <SortHeader label="Time (UTC)" k="timestamp" q={q} onSort={onSort} />
              <SortHeader label="Severity" k="severity" q={q} onSort={onSort} />
              <SortHeader label="Class" k="attackClass" q={q} onSort={onSort} />
              <th className="px-4 font-medium uppercase">Source → Destination</th>
              <th className="px-4 font-medium uppercase">Proto</th>
              <SortHeader label="Conf." k="confidence" q={q} onSort={onSort} />
              <SortHeader label="Status" k="status" q={q} onSort={onSort} />
            </tr>
          </thead>
          <tbody>
            {items.map((a) => (
              <tr key={a.id} tabIndex={0} onClick={() => open(a.id)} onKeyDown={(e) => e.key === 'Enter' && open(a.id)} className="cursor-pointer border-b border-line last:border-0 hover:bg-hover focus-visible:bg-hover focus-visible:outline-none">
                <td className="num px-4 py-2.5 text-fg-2">{time(a.timestamp)}</td>
                <td className="px-4 py-2.5"><SeverityBadge severity={a.severity} /></td>
                <td className="px-4 py-2.5"><ClassDot attackClass={a.attackClass} /></td>
                <td className="num px-4 py-2.5 text-fg-2">{a.srcIp}:{a.srcPort} → {a.dstIp}:{a.dstPort}</td>
                <td className="num px-4 py-2.5">{a.protocol}</td>
                <td className="num px-4 py-2.5">{(a.confidence * 100).toFixed(1)}%</td>
                <td className="px-4 py-2.5"><AlertStatusBadge status={a.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="space-y-2 md:hidden">
        {items.map((a) => (
          <li key={a.id}>
            <button type="button" onClick={() => open(a.id)} className="glass-1 w-full space-y-2 p-3 text-left">
              <div className="flex items-center justify-between gap-2">
                <SeverityBadge severity={a.severity} />
                <AlertStatusBadge status={a.status} />
              </div>
              <p className="font-medium"><ClassDot attackClass={a.attackClass} /></p>
              <p className="num break-all text-xs text-fg-2">{a.srcIp}:{a.srcPort} → {a.dstIp}:{a.dstPort}</p>
              <p className="num text-xs text-muted">{time(a.timestamp)} · {a.protocol} · {(a.confidence * 100).toFixed(1)}%</p>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
