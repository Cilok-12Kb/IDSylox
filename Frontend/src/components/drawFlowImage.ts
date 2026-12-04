import type { FeatureAllocation, FlowImage } from '../types'
import { colors } from '../theme/tokens'

function rgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

// Warna data — sengaja TIDAK mengikuti tema. Jangan diganti saat redesign.
const BASE = rgb(colors.data.base)
const BG = rgb(colors.data.bg)

/** Draw the flow image: brightness from feature value, block borders between features. */
export function drawFlowImage(
  ctx: CanvasRenderingContext2D,
  image: FlowImage,
  allocations: FeatureAllocation[],
  owner: number[],
  size: number,
  hoverIdx: number | null,
): void {
  const w = image.width
  const h = image.height
  const cell = size / w
  ctx.clearRect(0, 0, size, size)
  for (let p = 0; p < owner.length; p++) {
    const a = allocations[owner[p]]
    const v = Math.min(1, Math.max(0, 0.15 + a.intensity * 0.7 + (image.noise[p] - 0.5) * 0.12))
    const [r, g, b] = [0, 1, 2].map((c) => Math.round(BG[c] + (BASE[c] - BG[c]) * v))
    ctx.fillStyle = `rgb(${r},${g},${b})`
    ctx.fillRect((p % w) * cell, Math.floor(p / w) * cell, cell + 0.5, cell + 0.5)
  }

  const edges = (target: number | null, color: string, width: number) => {
    ctx.strokeStyle = color
    ctx.lineWidth = width
    ctx.beginPath()
    for (let p = 0; p < owner.length; p++) {
      const x = p % w
      const y = Math.floor(p / w)
      const o = owner[p]
      const inScope = target === null || o === target
      if (!inScope) continue
      const right = x < w - 1 ? owner[p + 1] : -1
      const left = x > 0 ? owner[p - 1] : -1
      const down = y < h - 1 ? owner[p + w] : -1
      const up = y > 0 ? owner[p - w] : -1
      if (right !== o && (target !== null || right !== -1)) { ctx.moveTo((x + 1) * cell, y * cell); ctx.lineTo((x + 1) * cell, (y + 1) * cell) }
      if (down !== o && (target !== null || down !== -1)) { ctx.moveTo(x * cell, (y + 1) * cell); ctx.lineTo((x + 1) * cell, (y + 1) * cell) }
      if (target !== null && left !== o) { ctx.moveTo(x * cell, y * cell); ctx.lineTo(x * cell, (y + 1) * cell) }
      if (target !== null && up !== o) { ctx.moveTo(x * cell, y * cell); ctx.lineTo((x + 1) * cell, y * cell) }
    }
    ctx.stroke()
  }
  edges(null, colors.data.edge, 1.5)
  if (hoverIdx !== null) edges(hoverIdx, colors.data.hover, 2)
}
