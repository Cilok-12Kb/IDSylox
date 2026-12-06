import type { DashboardData, LiveUpdate } from '../types'
import { buildDashboard } from '../mocks/dashboard'
import { emitLive } from '../mocks/live'
import { simulate } from './api'
import { API_URL, ApiError, USE_MOCK, handleUnauthorized, request } from './http'
import { setLiveStatus } from './liveStatus'

export const getDashboard = (): Promise<DashboardData> =>
  USE_MOCK ? simulate(buildDashboard) : request<DashboardData>('/dashboard')

type Listener = (u: LiveUpdate) => void

const listeners = new Set<Listener>()
let timer: ReturnType<typeof setTimeout> | null = null
let socket: WebSocket | null = null
let retry = 0

const wsUrl = (): string => {
  const base = API_URL.startsWith('http') ? API_URL : `${window.location.origin}${API_URL}`
  return `${base.replace(/^http/, 'ws')}/ws/live`
}

function emit(update: LiveUpdate): void {
  listeners.forEach((l) => l(update))
}

/* ---------- mock mode: one shared timer, a new flow every 3–5 s ---------- */
function scheduleMock(): void {
  timer = setTimeout(() => {
    const { flow, alert } = emitLive()
    emit({ flow, alert, data: buildDashboard() })
    scheduleMock()
  }, 3000 + Math.random() * 2000)
}

/* ---------- API mode: one shared WebSocket with exponential backoff ---------- */
function connect(): void {
  setLiveStatus(retry === 0 ? 'connecting' : 'disconnected')
  const ws = new WebSocket(wsUrl())
  socket = ws
  let opened = false
  ws.onopen = () => {
    opened = true
    retry = 0
    setLiveStatus('connected')
  }
  ws.onmessage = (ev: MessageEvent<string>) => {
    try {
      emit(JSON.parse(ev.data) as LiveUpdate)
    } catch {
      /* ignore a malformed frame */
    }
  }
  ws.onclose = (ev) => {
    if (socket !== ws) return // closed on purpose
    socket = null
    setLiveStatus('disconnected')
    if (ev.code === 4401) {
      // Session invalid (server accepted, then closed with 4401): NEVER reconnect. Stop the shared feed,
      // drop all subscribers and go to /login (full navigation = local logout).
      listeners.clear()
      stop()
      handleUnauthorized()
      return
    }
    if (listeners.size === 0) return
    const delay = Math.min(15_000, 1000 * 2 ** retry++)
    const reconnect = () => {
      timer = setTimeout(connect, delay)
    }
    if (opened) return reconnect()
    // Never opened (e.g. backend down, reported as 1006). Ask /auth/me whether the session expired (401 ->
    // /login) or the backend is merely unreachable (keep retrying with backoff).
    request('/auth/me', { skipUnauthorized: true }).then(reconnect, (e: unknown) => {
      if (e instanceof ApiError && e.status === 401) handleUnauthorized()
      else reconnect()
    })
  }
  ws.onerror = () => ws.close()
}

function start(): void {
  if (USE_MOCK) {
    setLiveStatus('connected')
    scheduleMock()
  } else {
    connect()
  }
}

function stop(): void {
  if (timer !== null) clearTimeout(timer)
  timer = null
  const ws = socket
  socket = null
  ws?.close()
  retry = 0
}

/**
 * Live feed. Mock mode: a new flow every 3–5 s from local mocks.
 * API mode: WebSocket /api/ws/live (auto-reconnect, status via useLiveStatus()).
 * One shared connection serves all subscribers; it closes when the last one leaves.
 * Returns an unsubscribe function.
 */
export function subscribeLive(onUpdate: Listener): () => void {
  listeners.add(onUpdate)
  if (timer === null && socket === null) start()
  return () => {
    listeners.delete(onUpdate)
    if (listeners.size === 0) stop()
  }
}
