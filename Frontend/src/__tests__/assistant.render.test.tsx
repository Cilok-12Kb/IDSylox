import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it } from 'vitest'
import { AiReportBadge, AI_BADGE } from '../components/AiReportBadge'
import { AssistantBubble, FALLBACK_BANNER } from '../components/AssistantBubble'
import { FALLBACK_TEXT } from '../utils/fallbackReasons'
import { AssistantPage } from '../pages/AssistantPage'
import type { Incident } from '../types'

Element.prototype.scrollIntoView = () => {}
afterEach(cleanup)

const msg = { id: 'a1', role: 'assistant' as const, content: 'Halo', timestamp: '2026-01-01T00:00:00Z' }

it('renders /assistant, sends a message and streams the template reply (mock mode)', async () => {
  render(<MemoryRouter initialEntries={['/assistant']}><AssistantPage /></MemoryRouter>)
  expect(screen.getByText('AI Assistant')).toBeTruthy()
  const sel = screen.getByLabelText(/Alert context/) as HTMLSelectElement
  await waitFor(() => expect(sel.options.length).toBeGreaterThan(1))
  fireEvent.change(sel, { target: { value: sel.options[1].value } })
  const chip = await screen.findByText('Langkah mitigasi')
  await waitFor(() => expect((chip as HTMLButtonElement).disabled).toBe(false), { timeout: 5000 })
  fireEvent.click(chip)
  await waitFor(() => expect(screen.getByRole('heading', { name: /Langkah Mitigasi/ })).toBeTruthy(), { timeout: 10000 })
  // The banner appears with the final `done` event, after the text has streamed in.
  await waitFor(() => expect(screen.getAllByText(FALLBACK_TEXT.disabled).length).toBeGreaterThan(0), { timeout: 5000 })
  // No incident marker: a chat answer never creates an incident.
  expect(screen.queryByText(/exists ·/)).toBeNull()
}, 20000)

it('shows no fallback banner for a real AI answer', () => {
  render(<AssistantBubble m={{ ...msg, fallback: false }} />)
  expect(screen.queryByText(FALLBACK_BANNER)).toBeNull()
})

it('shows banner, partial-error, stopped and out-of-scope IP warning states', () => {
  render(<AssistantBubble m={{ ...msg, fallback: true, reason: 'upstream_error', failed: 'The AI service timed out.', outOfScopeIp: true, stopped: true }} />)
  expect(screen.getByText(FALLBACK_BANNER)).toBeTruthy()
  expect(screen.getByRole('alert').textContent).toContain('timed out')
  expect(screen.getByRole('note').textContent).toContain('outside the lab network')
  expect(screen.getByText('Stopped.')).toBeTruthy()
})

const incident = (over: Partial<Incident>): Incident => ({
  id: 'INC-0001', title: 't', attackClass: 'Exploits', severity: 'high', status: 'open', srcIp: 'a', dstIp: 'b',
  startedAt: '', endedAt: '', alertIds: [], alertCount: 0, mitre: [], summary: '', source: 'ai_report', ...over,
})

it('badges AI reports and labels template fallbacks differently', () => {
  render(<AiReportBadge incident={incident({ reportMeta: { aiGenerated: true, model: 'm1', fallback: false, reason: null } })} />)
  expect(screen.getByText(new RegExp(AI_BADGE))).toBeTruthy()
  cleanup()
  render(<AiReportBadge incident={incident({ reportMeta: { aiGenerated: false, model: null, fallback: true, reason: 'timeout' } })} />)
  expect(screen.getByText(/AI unavailable — template report/)).toBeTruthy()
  expect(screen.queryByText(new RegExp(AI_BADGE))).toBeNull()
  cleanup()
  const { container } = render(<AiReportBadge incident={incident({ source: 'correlation' })} />)
  expect(container.textContent).toBe('')
})
