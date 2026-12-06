import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Area, AreaChart, ResponsiveContainer } from 'recharts'
import type { Kpi } from '../types'
import { accent, colors } from '../theme/tokens'
import { InfoTip } from './InfoTip'
import { AnimatedNumber, Skeleton } from './ui'

export function KpiCardSkeleton() {
  return (
    <div className="glass-1 space-y-3 p-5">
      <Skeleton className="h-3 w-28" />
      <Skeleton className="h-9 w-24" />
      <Skeleton className="h-10 w-full" />
    </div>
  )
}

/**
 * KPI: uppercase label, big gradient number (Space Grotesk, tabular), arrow delta
 * (attacks up = red, down = green), sparkline with gradient fill.
 */
export function KpiCard({ kpi }: { kpi: Kpi }) {
  const up = kpi.changePct >= 0
  const bad = up === kpi.higherIsWorse && kpi.changePct !== 0
  const tone = bad ? 'text-sev-critical-fg' : 'text-ok-fg'
  const gid = `kpi-${kpi.key}`
  const data = kpi.spark.map((v, i) => ({ i, v }))
  return (
    <div className="glass-1 grad-border card-hover p-5">
      <p className="t-label flex items-center gap-1">
        {kpi.label}
        {kpi.hint && <InfoTip text={kpi.hint} />}
      </p>
      <div className="mt-2 flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
        <p className="font-display text-[28px] font-semibold leading-none tabular-nums">
          <AnimatedNumber className="text-grad" value={kpi.value} decimals={kpi.decimals} />
          {kpi.unit && <span className="ml-1 font-sans text-sm font-normal text-muted">{kpi.unit}</span>}
        </p>
        <span className={`num flex items-center text-xs font-medium ${tone}`}>
          {up ? <ArrowUpRight size={14} aria-hidden /> : <ArrowDownRight size={14} aria-hidden />}
          {Math.abs(kpi.changePct).toFixed(1)}%
        </span>
      </div>
      {kpi.secondary && (
        <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
          {kpi.secondary.map((s) => (
            <div key={s.label} className="flex items-baseline gap-1">
              <dt className="text-muted">{s.label}</dt>
              <dd className="num font-medium text-fg-2">{s.value.toFixed(s.decimals)}{s.unit}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="mt-3 h-10" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id={`${gid}-stroke`} x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor={bad ? colors.sev.critical.fg : accent.from} />
                <stop offset="100%" stopColor={bad ? colors.sev.high.fg : accent.to} />
              </linearGradient>
              <linearGradient id={`${gid}-fill`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={bad ? colors.sev.critical.fg : accent.from} stopOpacity={0.28} />
                <stop offset="100%" stopColor={bad ? colors.sev.critical.fg : accent.to} stopOpacity={0} />
              </linearGradient>
            </defs>
            <Area
              type="monotone"
              dataKey="v"
              stroke={`url(#${gid}-stroke)`}
              fill={`url(#${gid}-fill)`}
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
