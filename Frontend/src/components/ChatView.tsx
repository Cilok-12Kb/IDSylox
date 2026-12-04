import { FilePlus2, Send, Sparkles } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { QUICK_ACTIONS } from './chatActions'
import { useStreamedText } from '../hooks/useStreamedText'
import { askAssistant, createIncidentReport } from '../services'
import type { ChatMessage, Incident } from '../types'
import { Markdown } from './Markdown'


interface Msg extends ChatMessage {
  stream?: boolean
  reportable?: boolean
}

function AssistantBubble({ m, onTick }: { m: Msg; onTick: () => void }) {
  const { visible, done } = useStreamedText(m.content, Boolean(m.stream))
  useEffect(() => {
    onTick()
  }, [visible, onTick])
  return (
    <div className="max-w-[95%] rounded-card border border-line bg-surface px-3 py-2">
      <Markdown source={visible} />
      {!done && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-accent align-middle" aria-hidden />}
    </div>
  )
}

interface Props {
  alertId?: string
  /** Called after an AI report is saved as an incident. */
  onReportSaved?: (incident: Incident) => void
}

/** Shared by the side panel and the /assistant page. Backend swap lives entirely in services/assistant.ts. */
export function ChatView({ alertId, onReportSaved }: Props) {
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState<Record<string, Incident>>({})
  const [savingId, setSavingId] = useState<string | null>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const scroll = useCallback(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [])

  useEffect(() => {
    scroll()
  }, [messages, busy, scroll])

  const send = async (text: string) => {
    const content = text.trim()
    if (!content || busy) return
    setInput('')
    setBusy(true)
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: 'user', content, timestamp: new Date().toISOString() }])
    try {
      const r = await askAssistant(alertId, content)
      setMessages((m) => [...m, { ...r.message, stream: true, reportable: r.reportable }])
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Unknown error'
      setMessages((m) => [...m, { id: `e-${Date.now()}`, role: 'assistant', content: `Assistant failed: ${msg}`, timestamp: new Date().toISOString() }])
    } finally {
      setBusy(false)
    }
  }

  const saveReport = async (m: Msg) => {
    if (!alertId) return
    setSavingId(m.id)
    try {
      const inc = await createIncidentReport(alertId, m.content)
      setSaved((s) => ({ ...s, [m.id]: inc }))
      onReportSaved?.(inc)
    } finally {
      setSavingId(null)
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        {messages.length === 0 && (
          <div className="space-y-2 text-muted">
            <Sparkles className="text-accent" size={20} aria-hidden />
            <p>{alertId ? `Ask about alert ${alertId}.` : 'Open an alert and use “Analyze with AI” to give the assistant context.'}</p>
            <p className="text-xs">Responses are mock data. The assistant only advises; a human approves every action.</p>
          </div>
        )}
        {messages.map((m) =>
          m.role === 'user' ? (
            <div key={m.id} className="ml-auto max-w-[85%] rounded-card bg-accent px-3 py-2 text-accent-fg">{m.content}</div>
          ) : (
            <div key={m.id} className="space-y-2">
              <AssistantBubble m={m} onTick={scroll} />
              {m.reportable && alertId && (
                saved[m.id] ? (
                  <p className="num text-xs text-ok-fg">Saved as {saved[m.id].id} (pending analyst review)</p>
                ) : (
                  <button type="button" disabled={savingId === m.id} onClick={() => void saveReport(m)} className="flex min-h-11 items-center gap-2 rounded-ctl border border-accent px-3 text-accent disabled:opacity-60">
                    <FilePlus2 size={16} aria-hidden />{savingId === m.id ? 'Saving…' : 'Create Incident Report'}
                  </button>
                )
              )}
            </div>
          ),
        )}
        {busy && <div className="w-28 animate-pulse rounded-card border border-line bg-surface px-3 py-2 text-muted">Thinking…</div>}
        <div ref={endRef} />
      </div>

      <div className="space-y-2 border-t border-line p-3">
        <div className="flex flex-wrap gap-2">
          {QUICK_ACTIONS.map((s) => (
            <button key={s} type="button" disabled={busy || !alertId} onClick={() => void send(s)} className="min-h-11 rounded-full border border-line px-3 text-xs text-fg-2 hover:bg-surface disabled:opacity-50">{s}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); void send(input) }} className="flex gap-2">
          <input aria-label="Message" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask the assistant…" className="min-h-11 min-w-0 flex-1 rounded-ctl border border-line bg-surface px-3 text-fg placeholder:text-muted" />
          <button type="submit" aria-label="Send" disabled={busy || !input.trim()} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-ctl bg-accent text-accent-fg disabled:opacity-50"><Send size={18} aria-hidden /></button>
        </form>
        <p className="text-center text-[11px] text-muted">Powered by Gemini (mock)</p>
      </div>
    </div>
  )
}

