import { useEffect, useState } from 'react'

/**
 * Simulated streaming: reveals `text` word by word. Returns the visible text and
 * whether streaming is finished. Real streaming (SSE) will replace this later.
 */
export function useStreamedText(text: string, enabled: boolean, msPerWord = 28) {
  const tokens = text.split(/(\s+)/) // keep whitespace so layout/newlines survive
  const [count, setCount] = useState(0)
  const total = tokens.length

  useEffect(() => {
    if (!enabled || count >= total) return
    const t = setTimeout(() => setCount((c) => Math.min(total, c + 2)), msPerWord)
    return () => clearTimeout(t)
  }, [enabled, count, total, msPerWord])

  if (!enabled) return { visible: text, done: true }
  return { visible: tokens.slice(0, count).join(''), done: count >= total }
}
