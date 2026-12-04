import type { TopAttacker, TopPort } from '../types'
import { ClassDot } from './ui'

function Bar({ value, max }: { value: number; max: number }) {
  return (
    <div className="h-1.5 w-full rounded-full bg-line" aria-hidden>
      <div
        className="h-full rounded-full bg-accent transition-all duration-700"
        style={{ width: `${(value / max) * 100}%` }}
      />
    </div>
  )
}

export function TopAttackers({ items }: { items: TopAttacker[] }) {
  const max = Math.max(1, ...items.map((i) => i.alerts))
  return (
    <ul className="space-y-3">
      {items.map((i) => (
        <li key={i.ip} className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="num">{i.ip}</span>
            <span className="num text-fg-2">{i.alerts}</span>
          </div>
          <Bar value={i.alerts} max={max} />
          <p className="text-xs text-muted">
            Mostly <ClassDot attackClass={i.topClass} />
          </p>
        </li>
      ))}
    </ul>
  )
}

export function TopPorts({ items }: { items: TopPort[] }) {
  const max = Math.max(1, ...items.map((i) => i.alerts))
  return (
    <ul className="space-y-3">
      {items.map((i) => (
        <li key={i.port} className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span>
              <span className="num">{i.port}</span>
              <span className="ml-2 text-xs text-muted">{i.service}</span>
            </span>
            <span className="num text-fg-2">{i.alerts}</span>
          </div>
          <Bar value={i.alerts} max={max} />
        </li>
      ))}
    </ul>
  )
}
