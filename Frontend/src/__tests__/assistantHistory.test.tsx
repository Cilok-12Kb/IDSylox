import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { HistoryMessage, HistoryPage } from '../types'

Element.prototype.scrollIntoView = () => {}

const msg = (over: Partial<HistoryMessage>): HistoryMessage => ({
  id: 'm-1', seq: 1, author: 'assistant', content: 'x', timestamp: '2026-12-09T12:00:00.000Z', intent: 'explain',
  language: 'en', provider: 'gemini', model: 'g', cached: false, fallback: false, reason: null, truncated: false,
  outOfScopeIp: false, ...over,
})

beforeEach(() => {
  vi.resetModules()
  vi.stubEnv('VITE_USE_MOCK', 'false')
  vi.stubEnv('VITE_API_URL', 'http://localhost:8000/api')
})
afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  localStorage.clear()
})

function stubFetch(pages: HistoryPage[]) {
  const calls: { url: string; init?: RequestInit }[] = []
  let i = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init })
    const page = pages[Math.min(i++, pages.length - 1)]
    return new Response(JSON.stringify(page), { status: 200, headers: { 'Content-Type': 'application/json' } })
  }))
  return calls
}

describe('language', () => {
  it('detects Indonesian from the browser language and falls back to English', async () => {
    const { detectLanguage } = await import('../theme/language')
    expect(detectLanguage('id-ID')).toBe('id')
    expect(detectLanguage('en-US')).toBe('en')
    expect(detectLanguage('fr')).toBe('en')
    expect(detectLanguage(undefined)).toBe('en')
  })

  it('persists the choice and streamAssistant sends it in the body', async () => {
    const { setLanguage } = await import('../theme/language')
    setLanguage('id')
    expect(localStorage.getItem('idsylox.language')).toBe('id')
    const calls: { body: string }[] = []
    vi.stubGlobal('fetch', vi.fn(async (_u: string, init?: RequestInit) => {
      calls.push({ body: String(init?.body) })
      return new Response('event: done\ndata: {"messageId":"m"}\n\n', { status: 200 })
    }))
    const { streamAssistant } = await import('../services/assistant')
    for await (const _ev of streamAssistant('alert-1', 'hi', undefined, 'explain')) void _ev
    expect(JSON.parse(calls[0].body)).toMatchObject({ alertId: 'alert-1', language: 'id', intent: 'explain', regenerate: false })
    for await (const _ev of streamAssistant('alert-1', 'hi', undefined, 'free', false, 'en')) void _ev
    expect(JSON.parse(calls[1].body).language).toBe('en')
  })
})

describe('history', () => {
  it('getAssistantHistory calls the additive GET endpoint with cursor and limit', async () => {
    const calls = stubFetch([{ alertId: 'alert-1', messages: [], hasMore: false }])
    const { getAssistantHistory } = await import('../services/assistant')
    await getAssistantHistory('alert-1', 7, 20)
    expect(calls[0].url).toBe('http://localhost:8000/api/assistant/history?alertId=alert-1&before=7&limit=20')
    expect(calls[0].init).toMatchObject({ method: 'GET', credentials: 'include' })
  })

  it('maps stored messages to bubbles: question, cached, fallback, reportable', async () => {
    const { fromHistory } = await import('../hooks/useChatStream')
    const out = fromHistory([
      msg({ id: 'm-1', seq: 1, author: 'user', content: 'jelaskan', intent: 'explain' }),
      msg({ id: 'm-2', seq: 2, content: 'jawaban', cached: true }),
      msg({ id: 'm-3', seq: 3, author: 'user', content: 'lain', intent: 'free' }),
      msg({ id: 'm-4', seq: 4, content: 'template', fallback: true, reason: 'disabled', intent: 'free' }),
    ])
    expect(out.map((m) => m.role)).toEqual(['user', 'assistant', 'user', 'assistant'])
    expect(out[1]).toMatchObject({ question: 'jelaskan', intent: 'explain', cached: true, reportable: true })
    expect(out[3]).toMatchObject({ question: 'lain', fallback: true, reason: 'disabled', reportable: false })
  })

  it('ChatView loads the stored conversation when it opens', async () => {
    stubFetch([{
      alertId: 'alert-1', hasMore: true,
      messages: [msg({ id: 'm-1', seq: 1, author: 'user', content: 'pertanyaan lama' }), msg({ id: 'm-2', seq: 2, content: 'jawaban lama', cached: true })],
    }])
    const { ChatView } = await import('../components/ChatView')
    const { MemoryRouter } = await import('react-router-dom')
    render(<MemoryRouter><ChatView alertId="alert-1" /></MemoryRouter>)
    await waitFor(() => expect(screen.getByText('pertanyaan lama')).toBeTruthy())
    expect(screen.getByText('jawaban lama')).toBeTruthy()
    expect(screen.getByText('cached')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Load earlier messages' })).toBeTruthy()
  })

  it('ChatView shows the empty hint when there is no stored history', async () => {
    stubFetch([{ alertId: 'alert-1', messages: [], hasMore: false }])
    const { ChatView } = await import('../components/ChatView')
    const { MemoryRouter } = await import('react-router-dom')
    render(<MemoryRouter><ChatView alertId="alert-1" /></MemoryRouter>)
    await waitFor(() => expect(screen.getByText('Ask about alert alert-1.')).toBeTruthy())
    expect(screen.queryByRole('button', { name: 'Load earlier messages' })).toBeNull()
  })
})
