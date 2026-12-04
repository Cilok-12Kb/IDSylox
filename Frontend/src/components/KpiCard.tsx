import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Area, AreaChart, ResponsiveContainer } from 'recharts'
import type { Kpi } from '../types'
import { colors } from '../theme/tokens'
import { Skeleton } from './ui'

export function KpiCardSkeleton() {
  return (
    <div className="glass-1 space-y-3 p-4">
      <Skeleton className="h-4 w-28" />
      <Skeleton className="h-8 w-24" />
      <Skeleton className="h-10 w-full" />
    </div>
  )
}

export function KpiCard({ kpi }: { kpi: Kpi }) {
  const up = kpi.changePct >= 0
  const bad = up === kpi.higherIsWorse && kpi.changePct !== 0
  const tone = bad ? 'text-sev-critical-fg' : 'text-ok-fg'
  const stroke = bad ? colors.sev.critical.fg : colors.accent
  const data = kpi.spark.map((v, i) => ({ i, v }))
  return (
    <div className="glass-1 p-4">
      <p className="text-muted">{kpi.label}</p>
      <div className="mt-1 flex items-baseline justify-between gap-2">
        <p className="num text-2xl font-semibold transition-all duration-500">
          {kpi.value.toLocaleString('en-US', {
            minimumFractionDigits: kpi.decimals,
            maximumFractionDigits: kpi.decimals,
          })}
          {kpi.unit && <span className="ml-1 text-sm text-muted">{kpi.unit}</span>}
        </p>
        <span className={`num flex items-center text-xs font-medium ${tone}`}>
          {up ? <ArrowUpRight size={14} aria-hidden /> : <ArrowDownRight size={14} aria-hidden />}
          {Math.abs(kpi.changePct).toFixed(1)}%
        </span>
      </div>
      <div className="mt-2 h-10" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
            <Area
              type="monotone"
              dataKey="v"
              stroke={stroke}
              fill={stroke}
              fillOpacity={0.12}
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
