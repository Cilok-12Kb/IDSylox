import type { ReactNode } from 'react'

interface Entry {
  name?: string | number
  value?: unknown
  color?: string
  payload?: { fill?: string }
}

/**
 * Recharts tooltip body (pass as <Tooltip content={<GlassTooltip .../>} />).
 * Recharts clones this element and injects active/payload/label.
 * Uses glass-pop (no blur): tooltips are transient and float above blurred cards.
 */
export function GlassTooltip({
  active,
  payload,
  label,
  labelFormatter,
  formatter,
}: {
  active?: boolean
  payload?: Entry[]
  label?: string | number
  labelFormatter?: (label: string | number) => ReactNode
  formatter?: (value: number) => string
}) {
  if (!active || !payload || payload.length === 0) return null
  const head = label !== undefined && label !== '' ? (labelFormatter ? labelFormatter(label) : String(label)) : null
  return (
    <div className="glass-pop !rounded-ctl px-3 py-2 text-xs">
      {head && <p className="mb-1 text-muted">{head}</p>}
      <ul className="space-y-0.5">
        {payload.map((p, i) => (
          <li key={`${p.name}-${i}`} className="flex items-center gap-2">
            <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: p.color ?? p.payload?.fill }} aria-hidden />
            <span className="text-fg-2">{p.name}</span>
            <span className="num ml-auto pl-3 text-fg">
              {formatter && typeof p.value === 'number' ? formatter(p.value) : String(p.value)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
