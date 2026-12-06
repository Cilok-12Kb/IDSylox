import {
  ATTACK_CLASSES,
  type AlertDetail,
  type AttackClass,
  type Flow,
  type NetflowFeature,
} from '../types'
import { pixelMap } from '../constants/pixelMap'
import { alerts } from './alerts'
import { flows } from './flows'
import { createRng } from './random'

/** Raw NetFlow fields shown in the "NetFlow features" table (illustrative). */
const RAW_FEATURES = [
  'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS',
  'L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'TCP_FLAGS', 'L7_PROTO', 'MIN_TTL', 'MAX_TTL',
  'LONGEST_FLOW_PKT', 'SHORTEST_FLOW_PKT', 'SRC_TO_DST_SECOND_BYTES', 'DST_TO_SRC_SECOND_BYTES',
  'RETRANSMITTED_IN_PKTS', 'NUM_PKTS_UP_TO_128_BYTES', 'TCP_WIN_MAX_IN', 'DNS_QUERY_TYPE',
] as const

function featureTable(f: Flow, r: () => number): NetflowFeature[] {
  const known: Record<string, number | string> = {
    IN_BYTES: f.inBytes,
    OUT_BYTES: f.outBytes,
    IN_PKTS: f.inPkts,
    OUT_PKTS: f.outPkts,
    FLOW_DURATION_MILLISECONDS: f.durationMs,
    L4_SRC_PORT: f.srcPort,
    L4_DST_PORT: f.dstPort,
    PROTOCOL: f.protocol === 'TCP' ? 6 : f.protocol === 'UDP' ? 17 : 1,
    L7_PROTO: f.l7Proto,
    TCP_FLAGS: f.protocol === 'TCP' ? [2, 18, 24, 27, 219][Math.floor(r() * 5)] : 0,
  }
  const rangeOf: Record<string, number> = {
    MIN_TTL: 64, MAX_TTL: 128, LONGEST_FLOW_PKT: 1500, SHORTEST_FLOW_PKT: 60,
    SRC_TO_DST_SECOND_BYTES: 90000, DST_TO_SRC_SECOND_BYTES: 90000,
    RETRANSMITTED_IN_PKTS: 6, NUM_PKTS_UP_TO_128_BYTES: 40, TCP_WIN_MAX_IN: 65535, DNS_QUERY_TYPE: 28,
  }
  return RAW_FEATURES.map((name) => ({
    name,
    value: known[name] ?? Math.round(r() * (rangeOf[name] ?? 100)),
  }))
}

/**
 * Dummy preprocessed feature vector (0..1), one value per model feature in pixelMap order.
 * One-hot columns (name ends in `_<code>`) are 0/1, scaled columns are spread over 0..1.
 * ILLUSTRATIVE ONLY until the backend returns real preprocessed vectors.
 */
function featureValues(r: () => number): number[] {
  return pixelMap.features.map((f) => {
    const oneHot = /_[0-9.]+$/.test(f.name)
    return oneHot ? (r() < 0.12 ? 1 : 0) : Math.round(r() ** 1.5 * 1000) / 1000
  })
}

export function buildAlertDetail(alertId: string): AlertDetail | undefined {
  const alert = alerts.find((a) => a.id === alertId)
  const flow = alert && flows.find((f) => f.id === alert.flowId)
  if (!alert || !flow) return undefined
  const r = createRng(Number(alert.id.replace(/\D/g, '')) * 7919 + 13)
  const features = featureTable(flow, r)

  const probs = Object.fromEntries(
    ATTACK_CLASSES.map((c) => [c, 0]),
  ) as Record<AttackClass, number>
  probs[alert.attackClass] = alert.confidence
  const rest = ATTACK_CLASSES.filter((c) => c !== alert.attackClass)
  const w = rest.map(() => r() ** 2)
  const wSum = w.reduce((s, v) => s + v, 0)
  rest.forEach((c, i) => {
    probs[c] = ((1 - alert.confidence) * w[i]) / wSum
  })

  return {
    alert,
    flow,
    features,
    related: flows
      .filter((f) => f.srcIp === flow.srcIp && f.id !== flow.id)
      .slice(0, 12),
    prediction: {
      flowId: flow.id,
      predictedClass: alert.attackClass,
      confidence: alert.confidence,
      probabilities: probs,
    },
    featureValues: featureValues(r),
    classNames: [...ATTACK_CLASSES],
  }
}
