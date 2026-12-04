import { Monitor, Router, Server, Skull, type LucideIcon } from 'lucide-react'
import type { NetworkNode, NetworkTopology, NodeKind } from '../types'

const W = 760
const H = 420
const POS: Record<string, { x: number; y: number }> = {
  kali: { x: 110, y: 110 },
  router: { x: 380, y: 210 },
  ubuntu: { x: 650, y: 110 },
  windows: { x: 380, y: 360 },
}
const ICON: Record<NodeKind, LucideIcon> = { attacker: Skull, router: Router, server: Server, ids: Monitor }
const R = 34

interface Props {
  topology: NetworkTopology
  selectedId: string | null
  onSelect: (id: string) => void
}

export function NetworkMap({ topology, selectedId, onSelect }: Props) {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="group" aria-label="Lab network topology">
      {topology.links.map((l) => {
        const a = POS[l.from]
        const b = POS[l.to]
        return (
          <g key={l.id}>
            <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={l.attacking ? 'stroke-sev-critical-fg/25' : 'stroke-line'} strokeWidth={6} strokeLinecap="round" />
            <line
              x1={a.x} y1={a.y} x2={b.x} y2={b.y}
              strokeWidth={2.5}
              strokeLinecap="round"
              strokeDasharray="6 10"
              className={`${l.attacking ? 'animate-dash-fast stroke-sev-critical-fg' : 'animate-dash stroke-accent-from'} motion-reduce:animate-none`}
            />
            <text x={(a.x + b.x) / 2} y={(a.y + b.y) / 2 - 10} textAnchor="middle" className={`num text-[11px] ${l.attacking ? 'fill-sev-critical-fg' : 'fill-muted'}`}>
              {l.flowsPerSec.toFixed(1)} fps
            </text>
          </g>
        )
      })}

      {topology.nodes.map((n) => (
        <Node key={n.id} node={n} selected={selectedId === n.id} onSelect={onSelect} />
      ))}
    </svg>
  )
}

function Node({ node, selected, onSelect }: { node: NetworkNode; selected: boolean; onSelect: (id: string) => void }) {
  const { x, y } = POS[node.id]
  const Icon = ICON[node.kind]
  const hot = node.attacking || node.status === 'under_attack'
  const ring = hot ? 'stroke-sev-critical-fg' : selected ? 'stroke-accent-from' : 'stroke-line'
  return (
    <g
      transform={`translate(${x} ${y})`}
      role="button"
      tabIndex={0}
      aria-label={`${node.label}${node.ip ? ` ${node.ip}` : ''}, ${hot ? 'under attack or attacking' : node.status}`}
      aria-pressed={selected}
      onClick={() => onSelect(node.id)}
      onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onSelect(node.id))}
      className="cursor-pointer outline-none [&:focus-visible>circle:nth-of-type(2)]:stroke-accent-from"
    >
      {hot && <circle r={R + 10} className="live-pulse fill-sev-critical-fg/15" style={{ transformOrigin: 'center', transformBox: 'fill-box' }} />}
      <circle r={R} className={`fill-surface ${ring}`} strokeWidth={selected ? 3 : 2} />
      <foreignObject x={-12} y={-12} width={24} height={24}>
        <Icon size={24} className={hot ? 'text-sev-critical-fg' : 'text-fg'} aria-hidden />
      </foreignObject>
      <text y={R + 18} textAnchor="middle" className="fill-fg text-[13px] font-medium">{node.label}</text>
      {node.ip && <text y={R + 34} textAnchor="middle" className="num fill-muted text-[11px]">{node.ip}</text>}
    </g>
  )
}
