import { ATTACK_CLASSES, type AttackClass, type ClassMetrics, type ModelInfo } from '../types'
import { pixelMap, totalFeatures } from '../constants/pixelMap'
import { createRng } from './random'

/**
 * ILLUSTRATIVE ONLY. Real architecture, metrics and file info come from the
 * research model (PRD §7.1). Metrics below are DERIVED from the mock confusion
 * matrix so the numbers are internally consistent.
 */
const SUPPORT: Record<AttackClass, number> = {
  Benign: 20000, Exploits: 3200, Fuzzers: 2400, Generic: 1800, Reconnaissance: 2000,
  DoS: 1500, Analysis: 600, Backdoor: 450, Shellcode: 400, Worms: 120,
}
const RECALL: Record<AttackClass, number> = {
  Benign: 0.997, Exploits: 0.975, Fuzzers: 0.96, Generic: 0.99, Reconnaissance: 0.98,
  DoS: 0.975, Analysis: 0.85, Backdoor: 0.9, Shellcode: 0.92, Worms: 0.88,
}

function buildConfusion(): number[][] {
  const r = createRng(4242)
  return ATTACK_CLASSES.map((c, i) => {
    const total = SUPPORT[c]
    const diag = Math.round(total * RECALL[c])
    const rest = total - diag
    const w = ATTACK_CLASSES.map((_, j) => (j === i ? 0 : r() ** 3 + 0.02))
    const wSum = w.reduce((s, v) => s + v, 0)
    const row = w.map((x) => Math.floor((x / wSum) * rest))
    row[i] = diag
    const left = total - row.reduce((s, v) => s + v, 0)
    row[w.indexOf(Math.max(...w))] += left
    return row
  })
}

const sum = (xs: number[]) => xs.reduce((s, v) => s + v, 0)

function deriveMetrics(m: number[][]): ClassMetrics[] {
  return ATTACK_CLASSES.map((attackClass, i) => {
    const tp = m[i][i]
    const rowSum = sum(m[i])
    const colSum = m.reduce((s, row) => s + row[i], 0)
    const precision = colSum ? tp / colSum : 0
    const recall = rowSum ? tp / rowSum : 0
    return {
      attackClass,
      precision,
      recall,
      f1: precision + recall ? (2 * precision * recall) / (precision + recall) : 0,
      support: rowSum,
      prAuc: precision * recall,
    }
  })
}

const confusion = buildConfusion()
const metrics = deriveMetrics(confusion)
const avg = (k: 'precision' | 'recall' | 'f1') => sum(metrics.map((x) => x[k])) / metrics.length

export const modelInfo: ModelInfo = {
  classNames: [...ATTACK_CLASSES],
  name: 'IDSylox CNN (mock)',
  version: 'v1.0.0-mock',
  framework: 'TensorFlow / Keras (version TBD)',
  fileName: 'idsylox_cnn_v1.h5',
  fileSizeMb: 3.9,
  trainedAt: '2026-10-18T08:15:00Z',
  latency: { valueMs: 11.8, device: 'backend-cpu' },
  dataset: { name: 'NF-UNSW-NB15-v3', samples: 162_350, train: 113_645, validation: 16_235, test: 32_470, features: totalFeatures },
  architecture: {
    input: `${pixelMap.imgRows} × ${pixelMap.imgCols} × 3 (adaptive-resolution flow-as-image)`,
    totalParams: 315_146,
    layers: [
      { name: 'conv2d_1', type: 'Conv2D 32 · 3×3 · ReLU', output: '30 × 30 × 32', params: 320 },
      { name: 'max_pool_1', type: 'MaxPooling2D 2×2', output: '15 × 15 × 32', params: 0 },
      { name: 'conv2d_2', type: 'Conv2D 64 · 3×3 · ReLU', output: '13 × 13 × 64', params: 18_496 },
      { name: 'max_pool_2', type: 'MaxPooling2D 2×2', output: '6 × 6 × 64', params: 0 },
      { name: 'flatten', type: 'Flatten', output: '2304', params: 0 },
      { name: 'dense_1', type: 'Dense 128 · ReLU', output: '128', params: 295_040 },
      { name: 'dropout', type: 'Dropout 0.5', output: '128', params: 0 },
      { name: 'dense_out', type: 'Dense 10 · Softmax', output: '10', params: 1_290 },
    ],
  },
  metrics,
  overall: {
    accuracy: sum(confusion.map((row, i) => row[i])) / sum(confusion.map(sum)),
    macroPrecision: avg('precision'),
    macroRecall: avg('recall'),
    macroF1: avg('f1'),
  },
  confusion,
}
