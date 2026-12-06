import { afterEach, beforeEach, expect, it, vi } from 'vitest'

/** Minimal controllable WebSocket. */
class FakeSocket {
  static instances: FakeSocket[] = []
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: ((e: { code: number }) => void) | null = null
  onerror: (() => void) | null = null
  url: string
  constructor(url: string) {
    this.url = url
    FakeSocket.instances.push(this)
  }
  close(): void {}
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.resetModules()
  vi.stubEnv('VITE_USE_MOCK', 'false')
  vi.stubEnv('VITE_API_URL', 'http://localhost:8000/api')
  FakeSocket.instances = []
  vi.stubGlobal('WebSocket', FakeSocket)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

it('uses ws:// URL and reports connected/disconnected', async () => {
  const live = await import('../services/live')
  const status = await import('../services/liveStatus')
  live.subscribeLive(() => undefined)
  expect(FakeSocket.instances[0].url).toBe('ws://localhost:8000/api/ws/live')
  FakeSocket.instances[0].onopen?.()
  expect(status.getLiveStatus()).toBe('connected')
})

it('close code 4401 -> redirect to /login and NO reconnect', async () => {
  const http = await import('../services/http')
  const handler = vi.fn()
  http.setUnauthorizedHandler(handler)
  const live = await import('../services/live')
  live.subscribeLive(() => undefined)
  const ws = FakeSocket.instances[0]
  ws.onopen?.()
  ws.onclose?.({ code: 4401 })
  expect(handler).toHaveBeenCalledTimes(1)
  await vi.advanceTimersByTimeAsync(60_000)
  expect(FakeSocket.instances).toHaveLength(1) // never reconnected
})

it('network drop after being open reconnects with backoff', async () => {
  const live = await import('../services/live')
  live.subscribeLive(() => undefined)
  const ws = FakeSocket.instances[0]
  ws.onopen?.()
  ws.onclose?.({ code: 1006 })
  await vi.advanceTimersByTimeAsync(1100)
  expect(FakeSocket.instances).toHaveLength(2)
})
