import { ATTACK_CLASSES, type AttackClass, type Flow, type Protocol } from '../types'
import { ATTACK_PORTS, ATTACK_WEIGHTS, L7, LAB, type AttackOnly } from './lab'
import { NOW, iso, pick, rand, randInt, rng, weighted } from './random'

const attackClasses = Object.keys(ATTACK_WEIGHTS) as AttackOnly[]

export function buildFlow(i: number, attack: boolean, ts: number): Flow {
  const label: AttackClass = attack
    ? weighted(attackClasses, attackClasses.map((c) => ATTACK_WEIGHTS[c]))
    : 'Benign'
  let srcIp: string
  let dstIp: string
  let dstPort: number
  let protocol: Protocol
  if (label === 'Benign') {
    srcIp = pick([LAB.windows, LAB.workstation, LAB.ubuntu])
    dstIp = srcIp === LAB.ubuntu ? pick([LAB.windows, LAB.workstation]) : LAB.ubuntu
    dstPort = pick([80, 443, 22, 53, 3306])
    protocol = dstPort === 53 ? 'UDP' : 'TCP'
  } else {
    srcIp = LAB.kali
    dstIp = label === 'Worms' ? pick([LAB.ubuntu, LAB.workstation]) : LAB.ubuntu
    dstPort = pick(ATTACK_PORTS[label])
    protocol = label === 'DoS' && dstPort === 53 ? 'UDP' : 'TCP'
  }
  const isDos = label === 'DoS'
  const inPkts = isDos ? randInt(1, 4) : randInt(2, 180)
  const outPkts = isDos ? 0 : randInt(1, 160)
  const correct = rng() < 0.94
  return {
    id: `flow-${String(i).padStart(5, '0')}`,
    timestamp: iso(ts),
    srcIp,
    dstIp,
    srcPort: randInt(32768, 60999),
    dstPort,
    protocol,
    l7Proto: L7[dstPort] ?? 'Unknown',
    inBytes: inPkts * randInt(40, 1400),
    outBytes: outPkts * randInt(40, 1400),
    inPkts,
    outPkts,
    durationMs: isDos ? randInt(0, 40) : randInt(5, 30000),
    label,
    predictedClass: correct ? label : pick(ATTACK_CLASSES),
    confidence: correct ? rand(0.82, 0.999) : rand(0.5, 0.8),
  }
}

function buildFlows(count: number): Flow[] {
  const spanMs = 24 * 3600_000
  const list: Flow[] = []
  for (let i = 0; i < count; i++) {
    const ts = NOW - spanMs + (i / count) * spanMs + rand(0, spanMs / count)
    list.push(buildFlow(i, rng() < 0.3, ts))
  }
  return list.sort((a, b) => b.timestamp.localeCompare(a.timestamp))
}

export const flows: Flow[] = buildFlows(600)
