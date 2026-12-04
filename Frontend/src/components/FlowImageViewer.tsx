import { useEffect, useMemo, useRef, useState } from 'react'
import { PADDING_OWNER, featureBox, featureIndexByName, ownerGrid, pixelMap, tierLabel } from '../constants/pixelMap'
import { colors } from '../theme/tokens'
import type { AlertDetail } from '../types'
import { drawFlowImage } from './drawFlowImage'
import { Toggle } from './Toggle'

/** Integer scale: one model pixel = SCALE × SCALE canvas pixels. */
const SCALE = 10
/** Gutter around the image so outlines sit outside the pixel area. */
const GUTTER = 6
const CANVAS_W = pixelMap.imgCols * SCALE + GUTTER * 2
const CANVAS_H = pixelMap.imgRows * SCALE + GUTTER * 2

interface Hover {
  row: number
  col: number
  x: number
  y: number
}

/** Rectangle just OUTSIDE (x, y, w, h), in image coordinates. */
function outlineOutside(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, color: string, lw: number) {
  ctx.strokeStyle = color
  ctx.lineWidth = lw
  ctx.strokeRect(GUTTER + x - lw / 2, GUTTER + y - lw / 2, w + lw, h + lw)
}

export function FlowImageViewer({
  detail,
  selectedFeature,
}: {
  detail: AlertDetail
  /** Feature name outlined in the image (set from the importance chart). */
  selectedFeature: string | null
}) {
  const { featureValues } = detail
  const [showZones, setShowZones] = useState(true)
  const [hover, setHover] = useState<Hover | null>(null)
  const baseRef = useRef<HTMLCanvasElement>(null)
  const overlayRef = useRef<HTMLCanvasElement>(null)
  const { counts, imgRows, imgCols, importantZonePixels: zone } = pixelMap

  const hoverOwner = hover ? ownerGrid[hover.row * imgCols + hover.col] : PADDING_OWNER
  const hoverFeature = hoverOwner !== PADDING_OWNER ? pixelMap.features[hoverOwner] : null
  const hoverValue = hoverOwner !== PADDING_OWNER ? featureValues[hoverOwner] ?? 0 : 0
  const selected = useMemo(() => {
    const i = selectedFeature ? featureIndexByName.get(selectedFeature) : undefined
    return i === undefined ? null : pixelMap.features[i]
  }, [selectedFeature])

  // Base layer: pixel colors only (viridis).
  useEffect(() => {
    const canvas = baseRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    canvas.width = CANVAS_W
    canvas.height = CANVAS_H
    ctx.setTransform(1, 0, 0, 1, GUTTER, GUTTER)
    drawFlowImage(ctx, pixelMap, ownerGrid, featureValues, SCALE)
  }, [featureValues])

  // Overlay layer: zone border, selection and hover outlines. Never recolors pixels.
  useEffect(() => {
    const canvas = overlayRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    canvas.width = CANVAS_W
    canvas.height = CANVAS_H
    ctx.clearRect(0, 0, CANVAS_W, CANVAS_H)
    if (showZones) outlineOutside(ctx, 0, 0, zone * SCALE, zone * SCALE, colors.data.textLight, 1)
    if (selected) {
      const b = featureBox(selected)
      outlineOutside(ctx, b.col * SCALE, b.row * SCALE, b.cols * SCALE, b.rows * SCALE, colors.data.edge, 4)
      outlineOutside(ctx, b.col * SCALE, b.row * SCALE, b.cols * SCALE, b.rows * SCALE, colors.data.hover, 2)
    }
    if (hover) {
      const b = hoverFeature
        ? featureBox(hoverFeature)
        : { row: hover.row, col: hover.col, rows: 1, cols: 1 }
      outlineOutside(ctx, b.col * SCALE, b.row * SCALE, b.cols * SCALE, b.rows * SCALE, colors.data.hover, 1)
    }
  }, [showZones, selected, hover, hoverFeature, zone])

  const onMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const col = Math.floor((((e.clientX - rect.left) / rect.width) * CANVAS_W - GUTTER) / SCALE)
    const row = Math.floor((((e.clientY - rect.top) / rect.height) * CANVAS_H - GUTTER) / SCALE)
    if (col < 0 || row < 0 || col >= imgCols || row >= imgRows) return setHover(null)
    setHover({ row, col, x: e.clientX - rect.left, y: e.clientY - rect.top })
  }

  const tipLeft = hover ? Math.max(0, Math.min(hover.x + 12, 384 - 224)) : 0
  const tipTop = hover ? Math.min(hover.y + 12, 384 - 130) : 0

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-muted">
          Adaptive-Resolution · {imgCols}×{imgRows} px · {counts.important + counts.regular} features
        </p>
        <div className="w-44">
          <Toggle label="Show zones" checked={showZones} onChange={setShowZones} />
        </div>
      </div>
      <div className="relative mx-auto w-full max-w-sm rounded-card border border-line bg-black p-2">
        <div className="relative aspect-square w-full">
          {/* Canvas pixels are data: solid black frame, no opacity/filter/blur, no smoothing. */}
          <canvas
            ref={baseRef}
            role="img"
            aria-label={`Flow converted to an adaptive-resolution ${imgCols} by ${imgRows} image`}
            className="absolute inset-0 h-full w-full bg-black"
            style={{ imageRendering: 'pixelated' }}
          />
          <canvas
            ref={overlayRef}
            aria-hidden
            onPointerMove={onMove}
            onPointerDown={onMove}
            onPointerLeave={() => setHover(null)}
            className="absolute inset-0 h-full w-full"
            style={{ touchAction: 'pan-y' }}
          />
          {hover && (
            <div
              className="pointer-events-none absolute z-10 w-56 glass-pop !rounded-ctl p-2.5 text-xs"
              style={{ left: tipLeft, top: tipTop }}
              role="tooltip"
            >
              {hoverFeature ? (
                <>
                  <p className="num mb-1 break-all font-medium text-fg">{hoverFeature.name}</p>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
                    <dt className="text-muted">Tier</dt><dd className="num text-right">{tierLabel(hoverFeature.tier)}</dd>
                    <dt className="text-muted">Rank</dt><dd className="num text-right">#{hoverFeature.rank}</dd>
                    <dt className="text-muted">Importance gain</dt><dd className="num text-right">{hoverFeature.gain.toFixed(2)}</dd>
                    <dt className="text-muted">Value</dt><dd className="num text-right">{hoverValue.toFixed(3)}</dd>
                  </dl>
                </>
              ) : (
                <>
                  <p className="mb-1 font-medium text-fg">Padding</p>
                  <p className="num text-muted">Value 0 · row {hover.row}, col {hover.col}</p>
                </>
              )}
            </div>
          )}
        </div>
      </div>
      <p className="text-xs text-muted">
        Adaptive-resolution {imgCols}×{imgRows} · {counts.important} important features ({pixelMap.blockSize}×{pixelMap.blockSize} px) ·{' '}
        {counts.regular} regular features (1×1 px) · {counts.padding} padding px
      </p>
    </div>
  )
}

