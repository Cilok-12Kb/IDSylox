import {
  ATTACK_CLASSES,
  type AlertDetail,
  type AttackClass,
  type Flow,
  type NetflowFeature,
} from '../types'
import { alerts } from './alerts'
import { flows } from './flows'
import { createRng } from './random'

/**
 * ILLUSTRATIVE ONLY. The real feature list, image size and importances come
 * from the research model (PRD §7.1) and must replace these once provided.
 */
const FEATURES = [
  ['IN_BYTES', 14], ['OUT_BYTES', 11], ['IN_PKTS', 10], ['OUT_PKTS', 8],
  ['FLOW_DURATION_MILLISECONDS', 9], ['L4_DST_PORT', 12], ['L4_SRC_PORT', 3],
  ['PROTOCOL', 4], ['TCP_FLAGS', 7], ['L7_PROTO', 6], ['MIN_TTL', 2], ['MAX_TTL', 2],
  ['LONGEST_FLOW_PKT', 4], ['SHORTEST_FLOW_PKT', 3], ['SRC_TO_DST_SECOND_BYTES', 3],
  ['DST_TO_SRC_SECOND_BYTES', 2], ['RETRANSMITTED_IN_PKTS', 2], ['NUM_PKTS_UP_TO_128_BYTES', 3],
  ['TCP_WIN_MAX_IN', 2], ['DNS_QUERY_TYPE', 1],
] as const

export const IMAGE_SIZE = 32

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
  return FEATURES.map(([name]) => ({
    name,
    value: known[name] ?? Math.round(r() * (rangeOf[name] ?? 100)),
  }))
}

/** Largest-remainder allocation so pixel counts sum exactly to `total`, each ≥ 1. */
function allocate(weights: readonly number[], total: number): number[] {
  const sum = weights.reduce((s, v) => s + v, 0)
  const raw = weights.map((w) => (w / sum) * total)
  const base = raw.map((v) => Math.max(1, Math.floor(v)))
  let diff = total - base.reduce((s, v) => s + v, 0)
  const order = raw
    .map((v, i) => ({ i, frac: v - Math.floor(v) }))
    .sort((a, b) => (diff > 0 ? b.frac - a.frac : a.frac - b.frac))
  for (let k = 0; diff !== 0; k = (k + 1) % order.length) {
    const i = order[k].i
    if (diff > 0) {
      base[i] += 1
      diff -= 1
    } else if (base[i] > 1) {
      base[i] -= 1
      diff += 1
    }
  }
  return base
}

const toOwner = (counts: number[]): number[] =>
  counts.flatMap((c, i) => Array<number>(c).fill(i))

export function buildAlertDetail(alertId: string): AlertDetail | undefined {
  const alert = alerts.find((a) => a.id === alertId)
  const flow = alert && flows.find((f) => f.id === alert.flowId)
  if (!alert || !flow) return undefined
  const r = createRng(Number(alert.id.replace(/\D/g, '')) * 7919 + 13)
  const total = IMAGE_SIZE * IMAGE_SIZE
  const importanceRaw = FEATURES.map(([, w]) => w)
  const impSum = importanceRaw.reduce((s, v) => s + v, 0)
  const weighted = allocate(importanceRaw, total)
  const uniform = allocate(importanceRaw.map(() => 1), total)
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
    allocations: FEATURES.map(([feature], i) => {
      const v = features[i].value
      return {
        feature,
        value: v,
        importance: importanceRaw[i] / impSum,
        pixels: weighted[i],
        uniformPixels: uniform[i],
        intensity: typeof v === 'number' ? Math.min(1, Math.log10(1 + v) / 5) : 0.5,
        gradcam: Math.min(1, (importanceRaw[i] / 14) * (0.4 + r() * 0.8)),
      }
    }),
    image: {
      width: IMAGE_SIZE,
      height: IMAGE_SIZE,
      ownerWeighted: toOwner(weighted),
      ownerUniform: toOwner(uniform),
      noise: Array.from({ length: total }, () => r()),
    },
  }
}
