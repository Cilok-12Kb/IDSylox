import type { DashboardData, LiveUpdate } from '../types'
import { buildDashboard } from '../mocks/dashboard'
import { emitLive } from '../mocks/live'
import { simulate } from './api'

export const getDashboard = (): Promise<DashboardData> => simulate(buildDashboard)

type Listener = (u: LiveUpdate) => void

const listeners = new Set<Listener>()
let timer: ReturnType<typeof setTimeout> | null = null

function schedule(): void {
  timer = setTimeout(() => {
    // One new flow (and alert, if malicious) per tick, shared by every subscriber.
    const { flow, alert } = emitLive()
    const update: LiveUpdate = { flow, alert, data: buildDashboard() }
    listeners.forEach((l) => l(update))
    schedule()
  }, 3000 + Math.random() * 2000)
}

/**
 * Live feed simulation: a new flow every 3–5 s. A single shared timer serves all
 * subscribers (dashboard, toasts), so mock data is generated once per tick.
 * Later: replace with one SSE/WebSocket connection; keep this signature.
 * Returns an unsubscribe function; the timer stops when the last subscriber leaves.
 */
export function subscribeLive(onUpdate: Listener): () => void {
  listeners.add(onUpdate)
  if (timer === null) schedule()
  return () => {
    listeners.delete(onUpdate)
    if (listeners.size === 0 && timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }
}
