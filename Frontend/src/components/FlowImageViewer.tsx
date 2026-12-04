import { useEffect, useRef, useState } from 'react'
import type { AlertDetail } from '../types'
import { drawFlowImage } from './drawFlowImage'

type Mode = 'weighted' | 'uniform'
const SIZE = 384

export function FlowImageViewer({ detail }: { detail: AlertDetail }) {
  const { image, allocations } = detail
  const [mode, setMode] = useState<Mode>('weighted')
  const [hover, setHover] = useState<{ idx: number; x: number; y: number } | null>(null)
  const ref = useRef<HTMLCanvasElement>(null)
  const owner = mode === 'weighted' ? image.ownerWeighted : image.ownerUniform

  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    const dpr = window.devicePixelRatio || 1
    canvas.width = SIZE * dpr
    canvas.height = SIZE * dpr
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    drawFlowImage(ctx, image, allocations, owner, SIZE, hover?.idx ?? null)
  }, [owner, image, allocations, hover])

  const onMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const px = Math.floor(((e.clientX - rect.left) / rect.width) * image.width)
    const py = Math.floor(((e.clientY - rect.top) / rect.height) * image.height)
    const idx = owner[py * image.width + px]
    setHover(idx === undefined ? null : { idx, x: e.clientX - rect.left, y: e.clientY - rect.top })
  }

  const a = hover ? allocations[hover.idx] : null
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted">{image.width}×{image.height} px · {allocations.length} features</p>
        <div role="group" aria-label="Allocation mode" className="flex rounded-ctl border border-line p-0.5">
          {(['weighted', 'uniform'] as const).map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
              className={`min-h-10 rounded-[8px] px-3 text-xs font-medium ${mode === m ? 'bg-accent text-accent-fg' : 'text-fg-2'}`}
            >
              {m === 'weighted' ? 'Importance-weighted' : 'Uniform'}
            </button>
          ))}
        </div>
      </div>
      <div className="relative mx-auto w-full max-w-sm rounded-card border border-line bg-black p-2">
        <canvas
          ref={ref}
          onPointerMove={onMove}
          onPointerDown={onMove}
          onPointerLeave={() => setHover(null)}
          role="img"
          aria-label={`Flow converted to a ${image.width} by ${image.height} image using ${mode} pixel allocation`}
          // Canvas pixels are data: sits on a solid #000 frame, no opacity/filter/blur anywhere.
          className="aspect-square w-full rounded-ctl border border-line bg-black"
          style={{ touchAction: 'pan-y' }}
        />
        {hover && a && (
          <div
            className="pointer-events-none absolute z-10 w-56 glass-pop !rounded-ctl p-2.5 text-xs"
            style={{ left: Math.max(0, Math.min(hover.x + 12, 384 - 224)), top: Math.min(hover.y + 12, 384 - 110) }}
            role="tooltip"
          >
            <p className="num mb-1 break-all font-medium text-fg">{a.feature}</p>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
              <dt className="text-muted">Value</dt><dd className="num text-right">{String(a.value)}</dd>
              <dt className="text-muted">Importance</dt><dd className="num text-right">{(a.importance * 100).toFixed(1)}%</dd>
              <dt className="text-muted">Pixels</dt>
              <dd className="num text-right">{mode === 'weighted' ? a.pixels : a.uniformPixels}</dd>
            </dl>
          </div>
        )}
      </div>
      <p className="text-xs text-muted">
        {mode === 'weighted'
          ? 'More important features receive more pixels.'
          : 'Baseline: every feature receives the same number of pixels, regardless of importance.'}
      </p>
    </div>
  )
}
