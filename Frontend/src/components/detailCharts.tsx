import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { classColors } from '../constants'
import { colors } from '../theme/tokens'
import { GlassTooltip } from './ui'
import { pixelMap } from '../constants/pixelMap'
import type { AttackClass, Prediction } from '../types'

export function ProbabilityChart({ prediction, classNames }: { prediction: Prediction; classNames: AttackClass[] }) {
  const data = classNames.map((c) => ({ name: c, p: prediction.probabilities[c] * 100 })).sort((a, b) => b.p - a.p)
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

const TOP_FEATURES = pixelMap.features.slice(0, 10).map((f) => ({ name: f.name, v: f.gain, rank: f.rank }))

/** Top-10 XGBoost gain from the training ranking. Click a bar to outline that feature's pixels. */
export function ImportanceChart({ selected, onSelect }: { selected: string | null; onSelect: (name: string | null) => void }) {
  return (
    <div className="space-y-2">
      <div className="h-72" role="img" aria-label="Top 10 features by importance gain">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={TOP_FEATURES} layout="vertical" margin={{ left: 8, right: 16, top: 4, bottom: 4 }}>
            <XAxis type="number" stroke={colors.grid} tick={{ fontSize: 11, fill: colors.dim }} />
            <YAxis type="category" dataKey="name" stroke={colors.grid} tick={{ fontSize: 10, fill: colors.dim, fontFamily: 'JetBrains Mono, monospace' }} width={170} interval={0} />
            <Tooltip content={<GlassTooltip formatter={(v) => v.toFixed(1)} />} cursor={{ fill: colors.hover }} />
            <Bar
              dataKey="v"
              name="Importance gain"
              radius={[0, 4, 4, 0]}
              isAnimationActive={false}
              cursor="pointer"
              onClick={(_, i) => onSelect(selected === TOP_FEATURES[i].name ? null : TOP_FEATURES[i].name)}
            >
              {TOP_FEATURES.map((d) => (
                <Cell key={d.name} fill={d.name === selected ? colors.data.base : colors.benign} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-muted">
        {selected ? <>Outlined in the image: <span className="num text-fg-2">{selected}</span> (click the bar again to clear)</> : 'Click a bar to outline that feature in the image.'}
      </p>
    </div>
  )
}
