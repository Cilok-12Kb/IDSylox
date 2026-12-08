import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { AssistantBubble, CACHED_LABEL, TRUNCATED_NOTE } from '../components/AssistantBubble'
import { IncidentMarker } from '../components/IncidentMarker'
import type { FallbackReason, Incident } from '../types'
import { FALLBACK_TEXT, fallbackHint } from '../utils/fallbackReasons'
import { poweredByLabel } from '../utils/poweredBy'

afterEach(cleanup)
const msg = { id: 'a1', role: 'assistant' as const, content: 'Halo', timestamp: '2026-01-01T00:00:00Z' }

it('shows a friendly banner for every fallback reason', () => {
  for (const [reason, text] of Object.entries(FALLBACK_TEXT)) {
    render(<AssistantBubble m={{ ...msg, fallback: true, reason }} />)
    expect(screen.getByText(text)).toBeTruthy()
    cleanup()
  }
  const reasons: FallbackReason[] = ['disabled', 'not_configured', 'local_unavailable', 'model_missing', 'busy', 'timeout', 'quota', 'upstream_error', 'auth_error', 'blocked', 'invalid_output']
  expect(Object.keys(FALLBACK_TEXT).sort()).toEqual([...reasons].sort())
})

it('tells how to fix a missing model or a stopped Ollama', () => {
  expect(fallbackHint('model_missing', 'qwen3.5:4b')).toBe('Run: ollama pull qwen3.5:4b')
  render(<AssistantBubble m={{ ...msg, fallback: true, reason: 'model_missing', model: 'qwen3.5:4b' }} />)
  expect(screen.getByText('Run: ollama pull qwen3.5:4b')).toBeTruthy()
  expect(fallbackHint('local_unavailable')).toContain('Start Ollama')
  expect(fallbackHint('timeout')).toBeNull()
})

it('labels cached answers and offers Regenerate only for cacheable intents', () => {
  const onRegenerate = vi.fn()
  render(<AssistantBubble m={{ ...msg, cached: true, intent: 'explain', question: 'q' }} canRegenerate onRegenerate={onRegenerate} />)
  expect(screen.getByText(CACHED_LABEL)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Regenerate' }))
  expect(onRegenerate).toHaveBeenCalledTimes(1)
  cleanup()
  render(<AssistantBubble m={{ ...msg, intent: 'free' }} canRegenerate onRegenerate={onRegenerate} />)
  expect(screen.queryByRole('button', { name: 'Regenerate' })).toBeNull()
  cleanup()
  render(<AssistantBubble m={{ ...msg, fallback: true, reason: 'disabled', intent: 'explain' }} canRegenerate onRegenerate={onRegenerate} />)
  expect(screen.queryByRole('button', { name: 'Regenerate' })).toBeNull()
})

it('shows the truncated note', () => {
  render(<AssistantBubble m={{ ...msg, truncated: true }} />)
  expect(screen.getByText(TRUNCATED_NOTE)).toBeTruthy()
})

const incident = (meta: Incident['reportMeta']): Incident => ({
  id: 'INC-0002', title: 't', attackClass: 'Exploits', severity: 'high', status: 'open', srcIp: 'a', dstIp: 'b',
  startedAt: '', endedAt: '', alertIds: [], alertCount: 0, mitre: [], summary: '', source: 'ai_report', reportMeta: meta,
})

it('shows the incident marker once in the header, taken from the incident reportMeta', () => {
  render(<MemoryRouter><IncidentMarker incident={incident({ aiGenerated: true, model: 'm', fallback: false, reason: null })} /></MemoryRouter>)
  expect(screen.getByRole('status').textContent).toBe('Incident INC-0002 exists · AI-generated')
  cleanup()
  render(<MemoryRouter><IncidentMarker incident={incident({ aiGenerated: false, model: null, fallback: true, reason: 'disabled' })} /></MemoryRouter>)
  expect(screen.getByRole('status').textContent).toBe('Incident INC-0002 exists · template')
})

it('builds the Powered-by label per provider', () => {
  const base = { configured: true, enabled: true, available: true, unavailableReason: null, privacy: '', effectiveConfig: {}, lastError: null }
  expect(poweredByLabel({ ...base, provider: 'ollama', model: 'qwen3.5:4b', local: true })).toBe('Powered by Ollama (qwen3.5:4b) · runs locally')
  expect(poweredByLabel({ ...base, provider: 'gemini', model: 'g', local: false })).toBe('Powered by Gemini (g)')
  expect(poweredByLabel({ ...base, provider: 'none', model: null, local: false, configured: false })).toBe('Template responses (AI off)')
  expect(poweredByLabel(null)).toBe('Template responses (AI off)')
})
