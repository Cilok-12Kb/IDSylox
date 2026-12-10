import { useCallback, useEffect, useRef, useState } from 'react'
import type { Msg } from '../components/AssistantBubble'
import { getAssistantHistory, streamAssistant } from '../services'
import { getLanguage } from '../theme/language'
import type { ChatIntent, HistoryMessage } from '../types'

/** Stored messages -> the shape ChatView renders. An answer's `question` is the user message right before it. */
export function fromHistory(items: HistoryMessage[]): Msg[] {
  const out: Msg[] = []
  let question: string | undefined
  for (const h of items) {
    if (h.author === 'user') {
      question = h.content
      out.push({ id: h.id, role: 'user', content: h.content, timestamp: h.timestamp })
    } else {
      out.push({
        id: h.id, role: 'assistant', content: h.content, timestamp: h.timestamp,
        intent: h.intent ?? undefined, question, model: h.model, cached: h.cached, fallback: h.fallback,
        reason: h.reason, truncated: h.truncated, outOfScopeIp: h.outOfScopeIp,
        // A stored AI answer can feed "Create Incident Report" (same rule as a live answer).
        reportable: Boolean(h.intent) && !h.fallback,
      })
    }
  }
  return out
}

/** Chat state + real SSE streaming (delta → done | error), with Stop via AbortController. */
export function useChatStream(alertId: string | undefined) {
  const [messages, setMessages] = useState<Msg[]>([])
  const [busy, setBusy] = useState(false)
  // The chat is remounted per alert (ChatView `key`), so this starts true once per conversation.
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [hasMore, setHasMore] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const oldest = useRef<number | undefined>(undefined)

  useEffect(() => () => abortRef.current?.abort(), [])

  // Load the stored thread when the chat opens (or the alert changes). State is only set in async callbacks.
  useEffect(() => {
    let cancelled = false
    getAssistantHistory(alertId)
      .then((page) => {
        if (cancelled) return
        oldest.current = page.messages[0]?.seq
        setHasMore(page.hasMore)
        // Keep anything the user already sent while the history was loading.
        setMessages((live) => [...fromHistory(page.messages), ...live])
      })
      .catch(() => {
        /* no stored history: start empty */
      })
      .finally(() => {
        if (!cancelled) setLoadingHistory(false)
      })
    return () => {
      cancelled = true
    }
  }, [alertId])

  const loadOlder = useCallback(async () => {
    if (!hasMore || oldest.current === undefined) return
    const page = await getAssistantHistory(alertId, oldest.current)
    oldest.current = page.messages[0]?.seq ?? oldest.current
    setHasMore(page.hasMore)
    setMessages((live) => [...fromHistory(page.messages), ...live])
  }, [alertId, hasMore])

  const patch = useCallback((id: string, change: Partial<Msg> | ((m: Msg) => Partial<Msg>)) => {
    setMessages((all) =>
      all.map((m) => (m.id === id ? { ...m, ...(typeof change === 'function' ? change(m) : change) } : m)),
    )
  }, [])

  const send = useCallback(
    async (text: string, intent: ChatIntent = 'free', regenerate = false) => {
      const content = text.trim()
      if (!content || busy) return
      setBusy(true)
      const now = Date.now()
      const botId = `a-${now}`
      setMessages((m) => [
        ...m,
        ...(regenerate ? [] : [{ id: `u-${now}`, role: 'user' as const, content, timestamp: new Date().toISOString() }]),
        { id: botId, role: 'assistant', content: '', timestamp: new Date().toISOString(), streaming: true, intent, question: content },
      ])
      let rendered = 0
      const ctrl = new AbortController()
      abortRef.current = ctrl
      try {
        for await (const ev of streamAssistant(alertId, content, ctrl.signal, intent, regenerate, getLanguage())) {
          if (ev.type === 'delta') {
            rendered += ev.text.length
            patch(botId, (m) => ({ content: m.content + ev.text }))
          } else if (ev.type === 'done') {
            if (import.meta.env.DEV) console.info(`[assistant] rendered chars=${rendered} truncated=${ev.truncated}`)
            patch(botId, {
              fallback: ev.fallback, reason: ev.reason, model: ev.model, cached: ev.cached, reportable: ev.reportable,
              outOfScopeIp: ev.outOfScopeIpDetected, truncated: ev.truncated,
            })
          } else patch(botId, { failed: ev.message })
        }
      } catch (e) {
        if (ctrl.signal.aborted) patch(botId, { stopped: true })
        else patch(botId, { failed: e instanceof Error ? e.message : 'Unknown error' })
      } finally {
        patch(botId, { streaming: false })
        abortRef.current = null
        setBusy(false)
      }
    },
    [alertId, busy, patch],
  )

  /** Ask again for the same question, bypassing the answer cache; the old answer is replaced. */
  const regenerate = useCallback(
    (m: Msg) => {
      if (!m.question || !m.intent) return
      setMessages((all) => all.filter((x) => x.id !== m.id))
      void send(m.question, m.intent, true)
    },
    [send],
  )

  const stop = useCallback(() => abortRef.current?.abort(), [])
  return { messages, busy, send, regenerate, stop, loadingHistory, hasMore, loadOlder }
}
