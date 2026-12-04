import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { classColors } from '../constants'
import { useMountAnimation } from '../hooks/useMountAnimation'
import { colors } from '../theme/tokens'
import { GlassTooltip } from './ui'
import { ATTACK_CLASSES, type AttackClass, type TrafficPoint } from '../types'

const hhmm = (iso: string) => new Date(iso).toISOString().slice(11, 16)

export function TrafficChart({ data }: { data: TrafficPoint[] }) {
  // Animate only the first render; live updates must not replay the whole chart.
  const first = useMountAnimation()
  // Recharts 3 deep-freezes the array it receives. The live mock mutates the SAME `traffic`
  // objects (mocks/live.ts), which then throws "read only property". Give the chart its own copy.
  // The array identity never changes between ticks, so copy on every render (not memoised).
  const chartData = data.map((p) => ({ ...p }))
  return (
    <div className="h-64 sm:h-72" role="img" aria-label="Traffic per minute, benign versus malicious, last 24 hours">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: -12 }}>
          <defs>
            <linearGradient id="gBenign" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.benign} stopOpacity={0.35} />
              <stop offset="100%" stopColor={colors.benign} stopOpacity={0} />
            </linearGradient>
            <linearGradient id="gMal" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.sev.critical.fg} stopOpacity={0.5} />
              <stop offset="100%" stopColor={colors.sev.critical.fg} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={colors.grid} vertical={false} />
          <XAxis dataKey="timestamp" tickFormatter={hhmm} stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} minTickGap={48} />
          <YAxis stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} width={48} />
          <Tooltip content={<GlassTooltip labelFormatter={(l) => `${hhmm(String(l))} UTC`} />} cursor={{ stroke: colors.dim }} />
          <Area type="monotone" name="Benign" dataKey="benign" stroke={colors.benign} fill="url(#gBenign)" strokeWidth={1.5} dot={false} isAnimationActive={first} animationDuration={800} />
          <Area type="monotone" name="Malicious" dataKey="malicious" stroke={colors.sev.critical.fg} fill="url(#gMal)" strokeWidth={1.5} dot={false} isAnimationActive={first} animationDuration={800} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function ClassDonut({ data }: { data: { attackClass: AttackClass; count: number }[] }) {
  const total = data.reduce((s, d) => s + d.count, 0)
  const sorted = [...data].sort((a, b) => ATTACK_CLASSES.indexOf(a.attackClass) - ATTACK_CLASSES.indexOf(b.attackClass))
  if (total === 0) return <p className="py-8 text-center text-muted">No flows yet.</p>
  return (
    <div className="flex flex-col items-center gap-5">
      <div className="relative h-44 w-44 shrink-0" role="img" aria-label="Attack class distribution">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            {/* Tooltip shows the class name next to its color (never a color alone). */}
            <Pie data={sorted} dataKey="count" nameKey="attackClass" innerRadius={52} outerRadius={80} paddingAngle={2} stroke="none" isAnimationActive={false}>
              {sorted.map((d) => (
                <Cell key={d.attackClass} fill={classColors[d.attackClass]} />
              ))}
            </Pie>
            <Tooltip content={<GlassTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-display text-2xl font-semibold tabular-nums">{total.toLocaleString('en-US')}</span>
          <span className="text-xs text-muted">flows</span>
        </div>
      </div>
      <ul className="grid w-full grid-cols-1 gap-x-6 gap-y-2 text-xs min-[420px]:grid-cols-2">
        {sorted.map((d) => (
          <li key={d.attackClass} className="flex min-w-0 items-center justify-between gap-3">
            <span className="flex min-w-0 items-center gap-2 text-fg-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: classColors[d.attackClass] }} aria-hidden />
              <span className="truncate">{d.attackClass}</span>
            </span>
            <span className="num shrink-0 text-muted">{d.count}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
