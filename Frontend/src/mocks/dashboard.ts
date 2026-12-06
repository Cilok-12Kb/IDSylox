import { ATTACK_CLASSES, type AttackClass, type DashboardData, type Kpi } from '../types'
import { alerts } from './alerts'
import { flows } from './flows'
import { L7 } from './lab'
import { traffic } from './infra'

const BUCKETS = 12
const sum = (xs: number[]) => xs.reduce((s, v) => s + v, 0)

function bucketize(values: number[], n = BUCKETS): number[] {
  const size = Math.ceil(values.length / n)
  return Array.from({ length: n }, (_, i) => sum(values.slice(i * size, (i + 1) * size)))
}

function change(spark: number[]): number {
  const half = spark.length / 2
  const prev = sum(spark.slice(0, half))
  const cur = sum(spark.slice(half))
  return prev === 0 ? 0 : ((cur - prev) / prev) * 100
}

/** Deterministic wobble for KPIs that have no real source yet (accuracy, latency). */
const wobble = (base: number, amp: number) =>
  Array.from({ length: BUCKETS }, (_, i) => base + Math.sin(i * 1.7) * amp)

export function buildDashboard(): DashboardData {
  const flowSpark = bucketize(traffic.map((p) => p.benign + p.malicious))
  const attackSpark = bucketize(traffic.map((p) => p.malicious))
  const activeCritical = alerts.filter(
    (a) => a.severity === 'critical' && a.status !== 'false_positive',
  )
  const critSpark = bucketize(
    traffic.map((p) => (p.malicious > 40 ? 1 : 0)),
  )
  const accSpark = wobble(98.4, 0.25)
  const latSpark = wobble(11.8, 1.4)

  const kpis: Kpi[] = [
    { key: 'flows', label: 'Total Flows (24h)', value: sum(flowSpark), decimals: 0, changePct: change(flowSpark), higherIsWorse: false, spark: flowSpark },
    { key: 'attacks', label: 'Attacks Detected', value: sum(attackSpark), decimals: 0, changePct: change(attackSpark), higherIsWorse: true, spark: attackSpark },
    { key: 'critical', label: 'Active Critical Alerts', value: activeCritical.length, decimals: 0, changePct: change(critSpark), higherIsWorse: true, spark: critSpark },
    { key: 'accuracy', label: 'Model Accuracy', value: 98.4, unit: '%', decimals: 1, changePct: 0.3, higherIsWorse: false, spark: accSpark, hint: 'Imbalanced dataset (Benign ~95%): high accuracy can mislead. Macro-F1 and MCC are more honest for rare attack classes.', secondary: [{ label: 'Macro-F1', value: 64.4, unit: '%', decimals: 1 }, { label: 'MCC', value: 0.852, decimals: 3 }] },
    { key: 'latency', label: 'Avg Inference Latency', value: 11.8, unit: 'ms', decimals: 1, changePct: -4.2, higherIsWorse: true, spark: latSpark },
  ]

  const dist = new Map<AttackClass, number>()
  flows.forEach((f) => dist.set(f.predictedClass, (dist.get(f.predictedClass) ?? 0) + 1))

  const bySrc = new Map<string, Map<AttackClass, number>>()
  const byPort = new Map<number, number>()
  alerts.forEach((a) => {
    const m = bySrc.get(a.srcIp) ?? new Map<AttackClass, number>()
    m.set(a.attackClass, (m.get(a.attackClass) ?? 0) + 1)
    bySrc.set(a.srcIp, m)
    byPort.set(a.dstPort, (byPort.get(a.dstPort) ?? 0) + 1)
  })

  return {
    kpis,
    traffic,
    classDistribution: ATTACK_CLASSES.map((c) => ({ attackClass: c, count: dist.get(c) ?? 0 })),
    recentAlerts: alerts.slice(0, 10),
    topAttackers: [...bySrc.entries()]
      .map(([ip, m]) => {
        const entries = [...m.entries()].sort((a, b) => b[1] - a[1])
        return { ip, alerts: sum(entries.map((e) => e[1])), topClass: entries[0][0] }
      })
      .sort((a, b) => b.alerts - a.alerts)
      .slice(0, 5),
    topPorts: [...byPort.entries()]
      .map(([port, n]) => ({ port, service: L7[port] ?? 'Unknown', alerts: n }))
      .sort((a, b) => b.alerts - a.alerts)
      .slice(0, 5),
  }
}
