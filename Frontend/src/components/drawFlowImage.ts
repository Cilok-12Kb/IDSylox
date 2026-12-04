import { viridisRgb } from '../constants/viridis'
import { PADDING_OWNER, type PixelMap } from '../constants/pixelMap'

/**
 * Draw the adaptive-resolution flow image: one integer-scaled square per pixel, no smoothing.
 * `values[i]` (0..1) is the value of `map.features[i]`; padding uses value 0 (viridis index 0),
 * exactly as at training time. Overlays (zones, hover, selection) are NOT drawn here.
 */
export function drawFlowImage(
  ctx: CanvasRenderingContext2D,
  map: PixelMap,
  owner: Int16Array,
  values: ArrayLike<number>,
  scale: number,
): void {
  ctx.imageSmoothingEnabled = false
  for (let p = 0; p < owner.length; p++) {
    const o = owner[p]
    const [r, g, b] = viridisRgb(o === PADDING_OWNER ? 0 : values[o] ?? 0)
    ctx.fillStyle = `rgb(${r},${g},${b})`
    ctx.fillRect((p % map.imgCols) * scale, Math.floor(p / map.imgCols) * scale, scale, scale)
  }
}
