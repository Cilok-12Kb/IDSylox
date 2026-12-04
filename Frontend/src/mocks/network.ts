import type { Alert, NetworkLink, NetworkNode, NetworkTopology } from '../types'
import { alerts } from './alerts'
import { flows } from './flows'
import { hosts } from './infra'
import { LAB } from './lab'

const OPEN = new Set(['new', 'investigating'])

/**
 * Lab topology: Kali ─┐
 *                     ├─ gateway ─ Ubuntu Server
 *       Windows (IDSylox) ┘
 * A node/link is "attacking" when it is the source of open (new/investigating) alerts.
 */
export function buildTopology(): NetworkTopology {
  const byIp = (ip: string) => hosts.find((h) => h.ip === ip)
  const asSrc = (ip: string): Alert[] => alerts.filter((a) => a.srcIp === ip)
  const asDst = (ip: string): Alert[] => alerts.filter((a) => a.dstIp === ip)
  const flowCount = (ip: string) => flows.filter((f) => f.srcIp === ip || f.dstIp === ip).length
  const openFrom = (ip: string) => asSrc(ip).filter((a) => OPEN.has(a.status))

  const mk = (
    id: string, kind: NetworkNode['kind'], label: string, ip: string | undefined, os: string,
    related: Alert[], attacking: boolean,
  ): NetworkNode => {
    const h = ip ? byIp(ip) : undefined
    return {
      id, kind, label, ip, os,
      status: h?.status ?? 'online',
      attacking,
      flowsPerSec: h?.flowsPerSec ?? 0,
      flowCount: ip ? flowCount(ip) : flows.length,
      alertCount: related.length,
      recentAlerts: [...related].sort((a, b) => b.timestamp.localeCompare(a.timestamp)).slice(0, 5),
    }
  }

  const kaliAttacking = openFrom(LAB.kali).length > 0
  const nodes: NetworkNode[] = [
    mk('kali', 'attacker', 'Kali Linux', LAB.kali, 'Kali Linux 2024.4 (attacker VM)', asSrc(LAB.kali), kaliAttacking),
    mk('router', 'router', 'Gateway', '192.168.56.100', 'Virtual router / host-only network', [], false),
    mk('ubuntu', 'server', 'Ubuntu Server', LAB.ubuntu, 'Ubuntu Server 22.04 (target VM)', asDst(LAB.ubuntu), false),
    mk('windows', 'ids', 'Windows 11 · IDSylox', LAB.windows, 'Windows 11 Pro (IDS host)', [], false),
  ]
  // The gateway has no entry in hosts; give it neutral numbers.
  const router = nodes[1]
  router.flowsPerSec = nodes[0].flowsPerSec + nodes[2].flowsPerSec
  router.status = 'online'
  nodes[2].status = kaliAttacking ? 'under_attack' : 'online'

  const link = (id: string, from: string, to: string, attacking: boolean, fps: number, count: number): NetworkLink => ({
    id, from, to, attacking, flowsPerSec: fps, alertCount: count,
  })
  const links: NetworkLink[] = [
    link('kali-router', 'kali', 'router', kaliAttacking, nodes[0].flowsPerSec, asSrc(LAB.kali).length),
    link('router-ubuntu', 'router', 'ubuntu', kaliAttacking, nodes[2].flowsPerSec, asDst(LAB.ubuntu).length),
    link('router-windows', 'router', 'windows', false, 12.4, 0),
  ]
  return { nodes, links, updatedAt: new Date().toISOString() }
}
