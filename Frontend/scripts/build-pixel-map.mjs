// Builds src/mocks/data/pixelMap.json from the real training artifacts.
// Usage: npm run build:pixelmap
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const modelsDir = resolve(here, '../../Backend/models')
const outFile = resolve(here, '../src/mocks/data/pixelMap.json')

function fail(msg) {
  console.error(`build-pixel-map: ${msg}`)
  process.exit(1)
}

function parseCsv(file) {
  const lines = readFileSync(resolve(modelsDir, file), 'utf8').trim().split(/\r?\n/)
  const header = lines[0].split(',')
  return lines.slice(1).map((line) => {
    const cells = line.split(',')
    return Object.fromEntries(header.map((h, i) => [h, cells[i]]))
  })
}

const config = JSON.parse(readFileSync(resolve(modelsDir, 'image_config.json'), 'utf8'))
const assignment = parseCsv('adaptive_feature_pixel_assignment.csv')
const ranking = parseCsv('feature_ranking.csv')

const rankByName = new Map(ranking.map((r) => [r.feature_name, r]))
const byFeature = new Map()
const padding = []
const seen = new Set()

for (const row of assignment) {
  const r = Number(row.pixel_row)
  const c = Number(row.pixel_col)
  const key = `${r},${c}`
  if (seen.has(key)) fail(`duplicate pixel ${key}`)
  seen.add(key)
  if (row.is_padding === 'True') {
    padding.push([r, c])
    continue
  }
  if (!byFeature.has(row.feature_name)) byFeature.set(row.feature_name, [])
  byFeature.get(row.feature_name).push([r, c])
}

const features = []
for (const [name, pixels] of byFeature) {
  const rk = rankByName.get(name)
  if (!rk) fail(`feature ${name} missing from feature_ranking.csv`)
  const tier = rk.tier
  const expected = tier === 'important' ? 4 : 1
  if (pixels.length !== expected) fail(`${name}: ${pixels.length} pixels, expected ${expected}`)
  features.push({
    name,
    rank: Number(rk.rank),
    gain: Number(rk.importance_gain),
    tier,
    pixels,
  })
}
features.sort((a, b) => a.rank - b.rank)

const important = features.filter((f) => f.tier === 'important').length
const regular = features.filter((f) => f.tier === 'regular').length
const counts = { important, regular, padding: padding.length }

const total = important * 4 + regular + padding.length
if (total !== config.img_rows * config.img_cols) fail(`pixel total ${total} != ${config.img_rows * config.img_cols}`)
if (seen.size !== total) fail('pixel count mismatch')
if (important !== config.n_important_features) fail(`important ${important} != config ${config.n_important_features}`)
if (regular !== config.n_regular_features) fail(`regular ${regular} != config ${config.n_regular_features}`)
if (padding.length !== config.n_padding_pixels) fail(`padding ${padding.length} != config ${config.n_padding_pixels}`)

// Model feature order (image_config.feature_order) + the SAME hash the backend serves at
// GET /api/model/feature-order: SHA-256 of "\n".join(feature_order), UTF-8.
const featureOrder = config.feature_order
if (featureOrder.length !== config.n_features) fail(`feature_order has ${featureOrder.length} names, expected ${config.n_features}`)
const mapped = new Set(features.map((f) => f.name))
if (mapped.size !== featureOrder.length || featureOrder.some((n) => !mapped.has(n))) fail('feature_order != features in pixel assignment')
const featureOrderHash = createHash('sha256').update(featureOrder.join('\n'), 'utf8').digest('hex')

const out = {
  imgRows: config.img_rows,
  imgCols: config.img_cols,
  blockSize: config.block_size,
  importantZonePixels: config.important_zone_pixels,
  counts,
  featureOrder,
  featureOrderHash,
  features,
  padding,
}

mkdirSync(dirname(outFile), { recursive: true })
writeFileSync(outFile, JSON.stringify(out) + '\n')
console.log(`pixelMap.json written: ${important} important x4 + ${regular} regular + ${padding.length} padding = ${total} px`)
