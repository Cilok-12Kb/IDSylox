import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { classColors } from '../constants'
import { colors } from '../theme/tokens'
import { GlassTooltip } from './ui'
import { ATTACK_CLASSES, type FeatureAllocation, type Prediction } from '../types'

export function ProbabilityChart({ prediction }: { prediction: Prediction }) {
  const data = ATTACK_CLASSES.map((c) => ({ name: c, p: prediction.probabilities[c] * 100 })).sort((a, b) => b.p - a.p)
  return (
    <div className="h-72" role="img" aria-label="Predicted probability for each of the 10 classes">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16, top: 4, bottom: 4 }}>
          <XAxis type="number" domain={[0, 100]} stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} unit="%" />
          <YAxis type="category" dataKey="name" stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} width={96} interval={0} />
          <Tooltip content={<GlassTooltip formatter={(v) => `${v.toFixed(2)}%`} />} cursor={{ fill: colors.hover }} />
          <Bar dataKey="p" name="Probability" radius={[0, 4, 4, 0]} isAnimationActive={false}>
            {data.map((d) => <Cell key={d.name} fill={classColors[d.name]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function ImportanceChart({ allocations }: { allocations: FeatureAllocation[] }) {
  const data = [...allocations]
    .sort((a, b) => b.importance - a.importance)
    .slice(0, 10)
    .map((a) => ({ name: a.feature, v: a.importance * 100 }))
  return (
    <div className="h-72" role="img" aria-label="Top 10 feature importances">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16, top: 4, bottom: 4 }}>
          <XAxis type="number" stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} unit="%" />
          <YAxis type="category" dataKey="name" stroke={colors.grid} tick={{ fontSize: 10, fill: colors.dim, fontFamily: 'JetBrains Mono, monospace' }} width={170} interval={0} />
          <Tooltip content={<GlassTooltip formatter={(v) => `${v.toFixed(1)}%`} />} cursor={{ fill: colors.hover }} />
          <Bar dataKey="v" name="Importance" fill={colors.benign} radius={[0, 4, 4, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
