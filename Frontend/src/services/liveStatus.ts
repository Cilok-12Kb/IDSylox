import { useEffect, useSyncExternalStore } from 'react'
import { subscribeLive } from './live'

export type LiveStatus = 'connected' | 'connecting' | 'disconnected'

let status: LiveStatus = 'connecting'
const listeners = new Set<() => void>()

/** Internal: called by the live service when the WebSocket state changes. */
export function setLiveStatus(next: LiveStatus): void {
  if (next === status) return
  status = next
  listeners.forEach((l) => l())
}

export const getLiveStatus = (): LiveStatus => status

function subscribeStatus(l: () => void): () => void {
  listeners.add(l)
  return () => listeners.delete(l)
}

/** Connection status of the live feed. Also keeps the feed connected while the caller is mounted. */
export function useLiveStatus(): LiveStatus {
  useEffect(() => subscribeLive(() => undefined), [])
  return useSyncExternalStore(subscribeStatus, getLiveStatus, getLiveStatus)
}
