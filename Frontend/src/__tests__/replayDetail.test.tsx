import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import { GroundTruthLine, HashMismatchWarning, HeuristicContributions, PipelineWarnings } from '../components/ReplayParts'
import { featureVectorToValues, pixelMap } from '../constants/pixelMap'
import { toAlertDetail } from '../services/alerts'
import type { AlertDetail, AttackClass } from '../types'
import { buildAlertDetail } from '../mocks/alertDetail'

const { featureOrder, featureOrderHash, features } = pixelMap

it('pixelMap carries the model feature order and its SHA-256', () => {
  expect(featureOrder).toHaveLength(736)
  expect(new Set(featureOrder)).toEqual(new Set(features.map((f) => f.name)))
  expect(featureOrderHash).toMatch(/^[0-9a-f]{64}$/)
})

it('maps a model-ordered vector to pixelMap order BY NAME when the hash matches', () => {
  const vector = featureOrder.map((_, i) => i / 1000) // value encodes model position
  const { values, ok } = featureVectorToValues(vector, featureOrderHash)
  expect(ok).toBe(true)
  features.forEach((f, i) => expect(values[i]).toBeCloseTo(featureOrder.indexOf(f.name) / 1000))
})

it('refuses to map when the hash differs or the length is wrong', () => {
  const vector = featureOrder.map(() => 1)
  expect(featureVectorToValues(vector, 'deadbeef').ok).toBe(false)
  expect(featureVectorToValues(vector, 'deadbeef').values.every((v) => v === 0)).toBe(true)
  expect(featureVectorToValues(vector.slice(1), featureOrderHash).ok).toBe(false)
})

function replayResponse(hash: string) {
  const base = buildAlertDetail('alert-0001') as AlertDetail
  const { featureValues: _drop, ...rest } = base
  void _drop
  return { ...rest, featureVector: featureOrder.map(() => 0.5), featureOrderHash: hash, groundTruth: 'DoS' as AttackClass }
}

it('toAlertDetail maps real vectors and flags a hash mismatch', () => {
  const ok = toAlertDetail(replayResponse(featureOrderHash))
  expect(ok.featureOrderMismatch).toBe(false)
  expect(ok.featureValues).toHaveLength(736)
  expect(ok.featureValues.every((v) => v === 0.5)).toBe(true)
  const bad = toAlertDetail(replayResponse('00'))
  expect(bad.featureOrderMismatch).toBe(true)
  expect(bad.featureValues.every((v) => v === 0)).toBe(true)
})

it('toAlertDetail leaves mock-style featureValues untouched', () => {
  const base = buildAlertDetail('alert-0001') as AlertDetail
  expect(toAlertDetail(base).featureValues).toEqual(base.featureValues)
})

it('shows ground truth and whether the model agrees', () => {
  const d = buildAlertDetail('alert-0001') as AlertDetail
  const wrong: AttackClass = d.prediction.predictedClass === 'DoS' ? 'Fuzzers' : 'DoS'
  const { rerender } = render(<GroundTruthLine detail={{ ...d, groundTruth: wrong }} />)
  expect(screen.getByTestId('ground-truth').textContent).toContain('Ground truth (replay):')
  expect(screen.getByTestId('ground-truth').textContent).toContain('model disagrees')
  rerender(<GroundTruthLine detail={{ ...d, groundTruth: d.prediction.predictedClass }} />)
  expect(screen.getByTestId('ground-truth').textContent).toContain('model agrees')
})

it('renders nothing without ground truth / warnings, and lists warnings when present', () => {
  const d = buildAlertDetail('alert-0001') as AlertDetail
  const { container } = render(<><GroundTruthLine detail={d} /><PipelineWarnings warnings={[]} /></>)
  expect(container.textContent).toBe('')
  render(<PipelineWarnings warnings={['unknown_category:PROTOCOL=250']} />)
  expect(screen.getByRole('alert').textContent).toContain('unknown_category:PROTOCOL=250')
})

it('labels contributions as heuristic and lists categorical features separately', () => {
  const d = buildAlertDetail('alert-0001') as AlertDetail
  render(
    <MemoryRouter>
      <HeuristicContributions detail={{ ...d, explanation: {
        label: 'heuristic',
        topContributions: [{ feature: 'MAX_TTL', value: 0.9, score: 0.001 }],
        activeCategorical: ['PROTOCOL_6'],
      } }} />
      <HashMismatchWarning />
    </MemoryRouter>,
  )
  expect(screen.getByText(/heuristic: not a model explanation/)).toBeTruthy()
  expect(screen.getByText('MAX_TTL')).toBeTruthy()
  expect(screen.getByText('PROTOCOL_6')).toBeTruthy()
  expect(screen.getByText(/Active categorical features/)).toBeTruthy()
  expect(screen.getByText(/Feature order mismatch/)).toBeTruthy()
})
