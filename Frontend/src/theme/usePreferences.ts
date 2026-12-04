import { useCallback, useEffect, useSyncExternalStore } from 'react'

/**
 * App-wide display preferences. A tiny external store (no Provider needed): every
 * component that reads a preference re-renders immediately when it changes, no reload.
 * Persisted in localStorage (try/catch). The OS setting prefers-reduced-motion is
 * ALWAYS honoured, even when the "reduce animation" toggle is off.
 */
export interface Preferences {
  /** "Kurangi transparansi": every glass surface becomes solid. */
  solidSurfaces: boolean
  /** "Kurangi animasi": no animation anywhere. */
  reduceMotion: boolean
  /** "Efek gelembung & air": bubbles, ripples, liquid, caustics. Default ON. */
  waterEffects: boolean
}

const KEYS: Record<keyof Preferences, string> = {
  solidSurfaces: 'idsylox.solidSurfaces', // same key as the earlier version: keeps saved choice
  reduceMotion: 'idsylox.reduceMotion',
  waterEffects: 'idsylox.waterEffects',
}
const DEFAULTS: Preferences = { solidSurfaces: false, reduceMotion: false, waterEffects: true }

function readOne<K extends keyof Preferences>(k: K): boolean {
  try {
    const v = localStorage.getItem(KEYS[k])
    return v === null ? DEFAULTS[k] : v === '1'
  } catch {
    return DEFAULTS[k]
  }
}

let state: Preferences = {
  solidSurfaces: readOne('solidSurfaces'),
  reduceMotion: readOne('reduceMotion'),
  waterEffects: readOne('waterEffects'),
}
const listeners = new Set<() => void>()

function applyToDocument(p: Preferences) {
  const d = document.documentElement.dataset
  d.solid = String(p.solidSurfaces)
  d.reduceMotion = String(p.reduceMotion)
  d.water = String(p.waterEffects)
}

export function setPreference<K extends keyof Preferences>(key: K, value: Preferences[K]): void {
  state = { ...state, [key]: value }
  applyToDocument(state)
  try {
    localStorage.setItem(KEYS[key], value ? '1' : '0')
  } catch {
    /* storage unavailable (private mode): the choice just won't persist */
  }
  listeners.forEach((l) => l())
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}
const getSnapshot = () => state

export function usePreferences(): Preferences {
  return useSyncExternalStore(subscribe, getSnapshot, getSnapshot)
}

/** Returns [value, setter] for a single preference. */
export function usePreference<K extends keyof Preferences>(key: K): [Preferences[K], (v: Preferences[K]) => void] {
  const value = usePreferences()[key]
  const set = useCallback((v: Preferences[K]) => setPreference(key, v), [key])
  return [value, set]
}

const mq = typeof window !== 'undefined' && typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null
const subscribeMq = (l: () => void) => {
  mq?.addEventListener('change', l)
  return () => mq?.removeEventListener('change', l)
}

/** True when the OS asks for reduced motion (always honoured). */
export function useSystemReducedMotion(): boolean {
  return useSyncExternalStore(subscribeMq, () => mq?.matches ?? false, () => false)
}

/** True when animation is allowed: neither the toggle nor the OS asks to reduce it. */
export function useMotionAllowed(): boolean {
  const { reduceMotion } = usePreferences()
  const system = useSystemReducedMotion()
  return !reduceMotion && !system
}

/** Call once in the layout so the saved choices are written to <html> on startup. */
export function useApplyPreferences(): void {
  useEffect(() => applyToDocument(state), [])
}
