import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { NetworkMap } from '../components/NetworkMap'
import { Card, ClassDot, ErrorState, SeverityBadge, Skeleton } from '../components/ui'
import { getTopology } from '../services'
import type { NetworkNode, NetworkTopology } from '../types'

const STATUS_TEXT = { online: 'Online', offline: 'Offline', under_attack: 'Under attack' } as const

function HostInfo({ node }: { node: NetworkNode }) {
  const hot = node.attacking || node.status === 'under_attack'
  const rows: [string, string][] = [
    ['IP', node.ip ?? '—'],
    ['OS', node.os],
    ['Flows (24h)', node.flowCount.toLocaleString('en-US')],
    ['Flows/sec', node.flowsPerSec.toFixed(1)],
    ['Related alerts', String(node.alertCount)],
  ]
  return (
    <Card title={node.label}>
      <p className={`mb-3 inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${hot ? 'bg-sev-critical-bg text-sev-critical-fg' : node.status === 'offline' ? 'bg-line text-fg-2' : 'bg-ok-bg text-ok-fg'}`}>
        {node.attacking ? 'Attacking' : STATUS_TEXT[node.status]}
      </p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-muted">{k}</dt>
            <dd className="num break-words text-right">{v}</dd>
          </div>
        ))}
      </dl>
      <h3 className="mb-2 mt-4 font-medium">Recent related alerts</h3>
      {node.recentAlerts.length === 0 ? (
        <p className="text-muted">No alerts for this host.</p>
      ) : (
        <ul className="space-y-2">
          {node.recentAlerts.map((a) => (
            <li key={a.id}>
              <Link to={`/alerts/${a.id}`} className="flex min-h-11 flex-wrap items-center justify-between gap-2 rounded-ctl border border-line px-3 py-2 hover:bg-panel">
                <ClassDot attackClass={a.attackClass} />
                <SeverityBadge severity={a.severity} />
                <span className="num w-full text-xs text-muted">{a.id} · {a.srcIp} → {a.dstIp}:{a.dstPort}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export function NetworkPage() {
  const [topo, setTopo] = useState<NetworkTopology | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const fetchTopo = useCallback(() => {
    getTopology().then(setTopo, (e: Error) => setError(e.message))
  }, [])
  useEffect(fetchTopo, [fetchTopo])

  if (error) return <ErrorState message={error} onRetry={() => { setError(null); fetchTopo() }} />
  if (!topo) return <div className="space-y-4" aria-busy="true"><Skeleton className="h-10 w-64" /><Skeleton className="h-96" /></div>

  const selected = topo.nodes.find((n) => n.id === selectedId) ?? null
  const attacking = topo.links.some((l) => l.attacking)

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Network</h1>
        <p className="text-muted">Lab topology (192.168.56.0/24). Click a node for host details.</p>
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <div className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
            <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 bg-accent" aria-hidden />Normal traffic</span>
            <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 bg-sev-critical-fg" aria-hidden />Attack in progress</span>
            <span className={attacking ? 'text-sev-critical-fg' : 'text-ok-fg'}>{attacking ? '⚠ Active attack detected' : '✓ No active attack'}</span>
          </div>
          <NetworkMap topology={topo} selectedId={selectedId} onSelect={setSelectedId} />
        </Card>
        {selected ? <HostInfo node={selected} /> : (
          <Card title="Host details"><p className="text-muted">Select a node on the map.</p></Card>
        )}
      </div>
    </div>
  )
}
