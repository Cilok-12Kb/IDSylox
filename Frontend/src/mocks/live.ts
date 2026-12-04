import type { Alert, Flow } from '../types'
import { alerts } from './alerts'
import { buildFlow, flows } from './flows'
import { SEVERITY_BY_CLASS, type AttackOnly } from './lab'
import { traffic } from './infra'
import { rng } from './random'

let seq = 100_000
let alertSeq = alerts.length

/** Produce one new live flow (≈35% malicious) and, if malicious, its alert. Mutates mock stores. */
export function emitLive(): { flow: Flow; alert: Alert | null } {
  const flow = buildFlow(seq++, rng() < 0.35, Date.now())
  flow.predictedClass = flow.label // live feed: keep it consistent
  flows.unshift(flow)
  const last = traffic[traffic.length - 1]
  if (flow.label === 'Benign') last.benign += 1
  else last.malicious += 1
  if (flow.predictedClass === 'Benign') return { flow, alert: null }
  const cls = flow.predictedClass as AttackOnly
  const alert: Alert = {
    id: `alert-${String(++alertSeq).padStart(4, '0')}`,
    flowId: flow.id,
    timestamp: flow.timestamp,
    srcIp: flow.srcIp,
    dstIp: flow.dstIp,
    srcPort: flow.srcPort,
    dstPort: flow.dstPort,
    protocol: flow.protocol,
    attackClass: cls,
    severity: SEVERITY_BY_CLASS[cls],
    confidence: flow.confidence,
    status: 'new',
    incidentId: null,
  }
  alerts.unshift(alert)
  return { flow, alert }
}
