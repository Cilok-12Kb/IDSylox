import { useCallback, useSyncExternalStore } from 'react'

/**
 * Language of assistant answers and reports ("UI language" for server-generated text). The interface labels
 * themselves are still English; this only decides the language the backend writes in.
 * Default: the browser language when it is Indonesian, otherwise English. Persisted in localStorage (try/catch).
 */
export type AppLanguage = 'en' | 'id'

const KEY = 'idsylox.language'

export function detectLanguage(nav: string | undefined = typeof navigator === 'undefined' ? undefined : navigator.language): AppLanguage {
  return nav?.toLowerCase().startsWith('id') ? 'id' : 'en'
}

function read(): AppLanguage {
  try {
    const v = localStorage.getItem(KEY)
    if (v === 'en' || v === 'id') return v
  } catch {
    /* storage unavailable */
  }
  return detectLanguage()
}

let current: AppLanguage = read()
const listeners = new Set<() => void>()

export function getLanguage(): AppLanguage {
  return current
}

export function setLanguage(next: AppLanguage): void {
  current = next
  try {
    localStorage.setItem(KEY, next)
  } catch {
    /* the choice just won't persist */
  }
  listeners.forEach((l) => l())
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}

/** [language, setter]; every component using it re-renders when it changes. */
export function useLanguage(): [AppLanguage, (l: AppLanguage) => void] {
  const lang = useSyncExternalStore(subscribe, getLanguage, getLanguage)
  const set = useCallback((l: AppLanguage) => setLanguage(l), [])
  return [lang, set]
}
