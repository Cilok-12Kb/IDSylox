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
import { colors } from '../theme/tokens'
import { ATTACK_CLASSES, type AttackClass, type TrafficPoint } from '../types'

const tooltipStyle = {
  backgroundColor: colors.panel,
  border: `1px solid ${colors.border}`,
  borderRadius: 10,
  color: colors.fg,
  fontSize: 12,
}

const hhmm = (iso: string) => new Date(iso).toISOString().slice(11, 16)

export function TrafficChart({ data }: { data: TrafficPoint[] }) {
  return (
    <div className="h-64 sm:h-72" role="img" aria-label="Traffic per minute, benign versus malicious, last 24 hours">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -12 }}>
          <defs>
            <linearGradient id="gBenign" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.accent} stopOpacity={0.35} />
              <stop offset="100%" stopColor={colors.accent} stopOpacity={0} />
            </linearGradient>
            <linearGradient id="gMal" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.sev.critical.fg} stopOpacity={0.5} />
              <stop offset="100%" stopColor={colors.sev.critical.fg} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={colors.border} vertical={false} />
          <XAxis dataKey="timestamp" tickFormatter={hhmm} stroke={colors.muted} tick={{ fontSize: 11 }} minTickGap={48} />
          <YAxis stroke={colors.muted} tick={{ fontSize: 11 }} width={48} />
          <Tooltip contentStyle={tooltipStyle} labelFormatter={(l) => `${hhmm(String(l))} UTC`} cursor={{ stroke: colors.muted }} />
          <Area type="monotone" name="Benign" dataKey="benign" stroke={colors.accent} fill="url(#gBenign)" strokeWidth={1.5} dot={false} isAnimationActive={false} />
          <Area type="monotone" name="Malicious" dataKey="malicious" stroke={colors.sev.critical.fg} fill="url(#gMal)" strokeWidth={1.5} dot={false} isAnimationActive={false} />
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
    <div className="flex flex-col items-center gap-4 sm:flex-row lg:flex-col xl:flex-row">
      <div className="relative h-44 w-44 shrink-0" role="img" aria-label="Attack class distribution">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={sorted} dataKey="count" nameKey="attackClass" innerRadius={52} outerRadius={80} paddingAngle={2} stroke="none">
              {sorted.map((d) => (
                <Cell key={d.attackClass} fill={classColors[d.attackClass]} />
              ))}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} itemStyle={{ color: colors.fg }} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="num text-lg font-semibold">{total.toLocaleString('en-US')}</span>
          <span className="text-xs text-muted">flows</span>
        </div>
      </div>
      <ul className="grid w-full grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
        {sorted.map((d) => (
          <li key={d.attackClass} className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-fg-2">
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: classColors[d.attackClass] }} aria-hidden />
              {d.attackClass}
            </span>
            <span className="num text-muted">{d.count}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
