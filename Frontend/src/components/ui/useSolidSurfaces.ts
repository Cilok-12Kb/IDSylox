import { useCallback, useEffect, useState } from 'react'

const KEY = 'idsylox.solidSurfaces'

function read(): boolean {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

function apply(on: boolean) {
  document.documentElement.dataset.solid = on ? 'true' : 'false'
}

/** Call once at startup (MainLayout) so the saved choice applies on every page. */
export function useApplySolidSurfaces() {
  useEffect(() => apply(read()), [])
}

/** "Reduce transparency" preference: every glass surface becomes solid. Persisted in localStorage. */
export function useSolidSurfaces(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(read)
  const set = useCallback((v: boolean) => {
    setOn(v)
    apply(v)
    try {
      localStorage.setItem(KEY, v ? '1' : '0')
    } catch {
      /* storage unavailable (private mode): the choice just won't persist */
    }
  }, [])
  return [on, set]
}
