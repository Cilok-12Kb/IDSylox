import { Gauge } from 'lucide-react'
import { colors } from '../theme/tokens'
import type { DashboardData, Severity } from '../types'
import { Card, LiquidFill } from './ui'

/** Threat score 0..100: weights open alerts by severity, share of malicious traffic, and active criticals. */
export function threatScore(data: DashboardData): number {
  const mal = data.traffic.slice(-30).reduce((s, p) => s + p.malicious, 0)
  const all = data.traffic.slice(-30).reduce((s, p) => s + p.benign + p.malicious, 0) || 1
  const critical = data.kpis.find((k) => k.key === 'critical')?.value ?? 0
  const share = Math.min(1, (mal / all) * 6) // 17% malicious already saturates the traffic term
  const crit = Math.min(1, critical / 20)
  return Math.round((share * 0.45 + crit * 0.55) * 100)
}

/** Level -> severity bands (low blue ... critical red), using the SAME severity colors as badges. */
export function threatBand(score: number): { severity: Severity; label: string } {
  if (score >= 75) return { severity: 'critical', label: 'Critical' }
  if (score >= 50) return { severity: 'high', label: 'High' }
  if (score >= 25) return { severity: 'medium', label: 'Elevated' }
  return { severity: 'low', label: 'Low' }
}

export function ThreatLevel({ data }: { data: DashboardData }) {
  const score = threatScore(data)
  const band = threatBand(score)
  const c = colors.sev[band.severity]
  return (
    <Card title="Threat level" icon={Gauge}>
      <div className="flex flex-wrap items-center gap-6">
        <LiquidFill value={score} from={c.fg} to={c.fg} label="Threat level" size={120}>
          <span className="font-display text-3xl font-semibold tabular-nums">{score}</span>
        </LiquidFill>
        <div className="space-y-1">
          <p className="t-label">Current level</p>
          <p className="font-display text-xl font-semibold" style={{ color: c.fg }}>{band.label}</p>
          <p className="max-w-sm text-sm text-muted">Based on the share of malicious traffic and the number of active critical alerts.</p>
        </div>
      </div>
    </Card>
  )
}
