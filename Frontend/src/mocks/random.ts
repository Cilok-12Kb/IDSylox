/** Seeded PRNG (mulberry32) so mock data is stable across reloads. */
export function createRng(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export const rng = createRng(20260126)

export const rand = (min: number, max: number): number => min + rng() * (max - min)
export const randInt = (min: number, max: number): number => Math.floor(rand(min, max + 1))
export const pick = <T>(arr: readonly T[]): T => arr[Math.floor(rng() * arr.length)]

export function weighted<T>(items: readonly T[], weights: readonly number[]): T {
  const total = weights.reduce((s, w) => s + w, 0)
  let r = rng() * total
  for (let i = 0; i < items.length; i++) {
    r -= weights[i]
    if (r <= 0) return items[i]
  }
  return items[items.length - 1]
}

/** Fixed reference "now" keeps timestamps deterministic relative to each other. */
export const NOW = Date.now()
export const iso = (ms: number): string => new Date(ms).toISOString()
