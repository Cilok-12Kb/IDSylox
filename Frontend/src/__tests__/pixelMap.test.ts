import { expect, it } from 'vitest'
import { PADDING_OWNER, ownerGrid, pixelMap } from '../constants/pixelMap'
import { VIRIDIS_LUT, viridisIndex, viridisRgb } from '../constants/viridis'

const { counts, features, padding, imgRows, imgCols, importantZonePixels: zone, blockSize } = pixelMap
const key = (p: readonly [number, number]) => `${p[0]},${p[1]}`

it('pixel counts are consistent with the 36×36 image', () => {
  expect(imgRows * imgCols).toBe(1296)
  const important = features.filter((f) => f.tier === 'important')
  const regular = features.filter((f) => f.tier === 'regular')
  expect(important).toHaveLength(counts.important)
  expect(regular).toHaveLength(counts.regular)
  expect(padding).toHaveLength(counts.padding)
  expect(important.every((f) => f.pixels.length === blockSize * blockSize)).toBe(true)
  expect(regular.every((f) => f.pixels.length === 1)).toBe(true)
  const total = counts.important * blockSize * blockSize + counts.regular + counts.padding
  expect(total).toBe(imgRows * imgCols)
})

it('has no duplicate pixels and every pixel is covered', () => {
  const all = [...features.flatMap((f) => f.pixels), ...padding].map(key)
  expect(all).toHaveLength(imgRows * imgCols)
  expect(new Set(all).size).toBe(all.length)
  expect(all.every((k) => k.split(',').every((n) => Number(n) >= 0 && Number(n) < imgRows))).toBe(true)
})

it('keeps padding out of the feature list', () => {
  expect(features.some((f) => f.name.startsWith('__PAD'))).toBe(false)
  expect(new Set(features.map((f) => f.name)).size).toBe(features.length)
  expect([...ownerGrid].filter((o) => o === PADDING_OWNER)).toHaveLength(counts.padding)
})

it('important zone holds exactly the important pixels (importantZonePixels²)', () => {
  expect(zone * zone).toBe(counts.important * blockSize * blockSize)
  const important = features.filter((f) => f.tier === 'important')
  const pixels = important.flatMap((f) => f.pixels)
  expect(pixels).toHaveLength(zone * zone)
  expect(pixels.every(([r, c]) => r < zone && c < zone)).toBe(true)
  // Regular features and padding never fall inside the important zone.
  const outside = [...features.filter((f) => f.tier === 'regular').flatMap((f) => f.pixels), ...padding]
  expect(outside.every(([r, c]) => r >= zone || c >= zone)).toBe(true)
})

it('important features occupy aligned blocks', () => {
  for (const f of features.filter((x) => x.tier === 'important')) {
    const rs = f.pixels.map((p) => p[0])
    const cs = f.pixels.map((p) => p[1])
    expect(Math.max(...rs) - Math.min(...rs)).toBe(blockSize - 1)
    expect(Math.max(...cs) - Math.min(...cs)).toBe(blockSize - 1)
    expect(Math.min(...rs) % blockSize).toBe(0)
    expect(Math.min(...cs) % blockSize).toBe(0)
  }
})

it('viridis LUT follows idx = min(floor(clip(v,0,1)*256), 255)', () => {
  expect(VIRIDIS_LUT).toHaveLength(256)
  expect(viridisIndex(0)).toBe(0)
  expect(viridisIndex(0.5)).toBe(128)
  expect(viridisIndex(1)).toBe(255)
  expect(viridisIndex(-3)).toBe(0)
  expect(viridisIndex(7)).toBe(255)
  expect(viridisRgb(0)).toEqual([68, 1, 84])
  expect(viridisRgb(0.5)).toEqual([32, 144, 140])
  expect(viridisRgb(1)).toEqual([253, 231, 36])
})
