import type { Host, TrafficPoint } from '../types'
import { alerts } from './alerts'
import { LAB } from './lab'
import { NOW, iso, rand, randInt, rng } from './random'

const baseHosts: Omit<Host, 'alerts24h'>[] = [
  { id: 'host-kali', hostname: 'kali-attacker', ip: LAB.kali, role: 'attacker', os: 'Kali Linux 2024.4', status: 'online', flowsPerSec: 41.2, lastSeen: iso(NOW - 2_000) },
  { id: 'host-ubuntu', hostname: 'ubuntu-server', ip: LAB.ubuntu, role: 'server', os: 'Ubuntu Server 22.04', status: 'under_attack', flowsPerSec: 58.7, lastSeen: iso(NOW - 1_000) },
  { id: 'host-windows', hostname: 'win11-host', ip: LAB.windows, role: 'host', os: 'Windows 11 Pro', status: 'online', flowsPerSec: 12.4, lastSeen: iso(NOW - 1_500) },
  { id: 'host-sensor', hostname: 'idsylox-sensor', ip: LAB.sensor, role: 'sensor', os: 'Ubuntu Server 22.04', status: 'online', flowsPerSec: 0, lastSeen: iso(NOW - 500) },
  { id: 'host-ws', hostname: 'win11-workstation', ip: LAB.workstation, role: 'host', os: 'Windows 11 Pro', status: 'offline', flowsPerSec: 0, lastSeen: iso(NOW - 3 * 3600_000) },
]

export const hosts: Host[] = baseHosts.map((h) => ({
  ...h,
  alerts24h: alerts.filter((a) => a.dstIp === h.ip || a.srcIp === h.ip).length,
}))

/** 1440 points: one per minute over the last 24h, with attack bursts. */
export const traffic: TrafficPoint[] = (() => {
  const points: TrafficPoint[] = []
  const bursts = [180, 520, 910, 1260]
  for (let m = 0; m < 1440; m++) {
    const daily = 40 + 25 * Math.sin((m / 1440) * Math.PI * 2 - 1.2)
    const burst = bursts.reduce((s, c) => s + 90 * Math.exp(-(((m - c) / 18) ** 2)), 0)
    const fps = Math.max(2, daily + burst + rand(-6, 6))
    points.push({
      timestamp: iso(NOW - (1439 - m) * 60_000),
      benign: Math.round(fps * 60 * 0.9) - Math.round(burst * 60 * 0.7),
      malicious: Math.round(burst * 60 * 0.7 + (rng() < 0.2 ? rand(5, 40) : rand(0, 6))),
      flowsPerSec: Math.round(fps * 10) / 10,
      bytesPerSec: Math.round(fps * rand(700, 1100)),
      alerts: burst > 20 ? randInt(2, 9) : rng() < 0.05 ? 1 : 0,
    })
  }
  return points
})()
