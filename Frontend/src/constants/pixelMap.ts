import raw from '../mocks/data/pixelMap.json'

export type PixelTier = 'important' | 'regular'
export type PixelCoord = readonly [row: number, col: number]

export interface PixelMapFeature {
  name: string
  rank: number
  gain: number
  tier: PixelTier
  pixels: PixelCoord[]
}

/** Real feature→pixel assignment from training (Backend/models, see scripts/build-pixel-map.mjs). */
export interface PixelMap {
  imgRows: number
  imgCols: number
  blockSize: number
  importantZonePixels: number
  counts: { important: number; regular: number; padding: number }
  /** Model feature order (backend `feature_order`); `features` below is sorted by importance rank. */
  featureOrder: string[]
  /** SHA-256 of featureOrder.join("\n"); must equal GET /api/model/feature-order `hash`. */
  featureOrderHash: string
  features: PixelMapFeature[]
  padding: PixelCoord[]
}

export const pixelMap = raw as unknown as PixelMap

/** Owner value for padding pixels in the owner grid. */
export const PADDING_OWNER = -1

/** Row-major grid (imgRows × imgCols); each cell is a feature index into `map.features`, or PADDING_OWNER. */
export function buildOwnerGrid(map: PixelMap): Int16Array {
  const grid = new Int16Array(map.imgRows * map.imgCols).fill(PADDING_OWNER)
  map.features.forEach((f, i) => {
    for (const [r, c] of f.pixels) grid[r * map.imgCols + c] = i
  })
  return grid
}

export const ownerGrid = buildOwnerGrid(pixelMap)

export const featureIndexByName: ReadonlyMap<string, number> = new Map(
  pixelMap.features.map((f, i) => [f.name, i]),
)

export const totalFeatures = pixelMap.counts.important + pixelMap.counts.regular

/** Bounding box (in pixels) of a feature's pixels. */
export function featureBox(f: PixelMapFeature): { row: number; col: number; rows: number; cols: number } {
  const rs = f.pixels.map((p) => p[0])
  const cs = f.pixels.map((p) => p[1])
  const row = Math.min(...rs)
  const col = Math.min(...cs)
  return { row, col, rows: Math.max(...rs) - row + 1, cols: Math.max(...cs) - col + 1 }
}

/** "Important 2×2" / "Regular 1×1". Block size comes from the pixel map. */
export function tierLabel(tier: PixelTier, map: PixelMap = pixelMap): string {
  return tier === 'important'
    ? `Important ${map.blockSize}×${map.blockSize}`
    : 'Regular 1×1'
}

/**
 * Backend feature vectors follow the MODEL order; `pixelMap.features` follows importance rank. Map by NAME,
 * and only after the order hash matches. On mismatch nothing is mapped (`ok: false`, all zeros).
 */
export function featureVectorToValues(
  vector: ArrayLike<number>,
  hash: string,
  map: PixelMap = pixelMap,
): { values: number[]; ok: boolean } {
  const ok = hash === map.featureOrderHash && vector.length === map.featureOrder.length
  if (!ok) return { values: map.features.map(() => 0), ok }
  const at = new Map(map.featureOrder.map((name, i) => [name, i]))
  return { values: map.features.map((f) => vector[at.get(f.name) ?? -1] ?? 0), ok }
}
