import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { HostStatusBadge } from '../components/Badges'
import { Card, EmptyState, ErrorState, Skeleton } from '../components/ui'
import { getHosts } from '../services'
import type { Host } from '../types'

const ROLE: Record<Host['role'], string> = { attacker: 'Attacker VM', server: 'Target server', host: 'Host', sensor: 'Sensor' }

export function HostsPage() {
  const [hosts, setHosts] = useState<Host[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = useCallback(() => {
    getHosts().then(setHosts, (e: Error) => setErr(e.message))
  }, [])
  useEffect(load, [load])

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Hosts</h1>
        <p className="text-muted">Machines seen in the lab network (192.168.56.0/24).</p>
      </div>
      {err ? (
        <ErrorState message={err} onRetry={() => { setErr(null); load() }} />
      ) : !hosts ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Loading hosts">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-40" />)}</div>
      ) : hosts.length === 0 ? (
        <EmptyState title="No hosts discovered yet" hint="Hosts appear once the sensor sees traffic." />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {hosts.map((h) => (
            <Card key={h.id}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="truncate font-display font-semibold">{h.hostname}</h2>
                  <p className="num text-fg-2">{h.ip}</p>
                </div>
                <HostStatusBadge status={h.status} />
              </div>
              <p className="mt-2 text-muted">{ROLE[h.role]} · {h.os}</p>
              <dl className="mt-3 grid grid-cols-2 gap-2">
                <div><dt className="text-xs text-muted">Flows/sec</dt><dd className="num text-lg">{h.flowsPerSec.toFixed(1)}</dd></div>
                <div><dt className="text-xs text-muted">Alerts (24h)</dt><dd className="num text-lg">{h.alerts24h}</dd></div>
              </dl>
              <Link to={`/alerts?ip=${h.ip}`} className="mt-3 inline-flex min-h-11 items-center text-accent hover:underline">View alerts →</Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
