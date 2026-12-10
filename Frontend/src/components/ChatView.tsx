import { FilePlus2, Send, Sparkles, Square } from 'lucide-react'
import { motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { AssistantBubble } from './AssistantBubble'
import { IncidentMarker } from './IncidentMarker'
import { QUICK_ACTIONS } from './chatActions'
import { useAssistantStatus } from '../hooks/useAssistantStatus'
import { useChatStream } from '../hooks/useChatStream'
import { useFadeUp } from '../hooks/useFadeUp'
import { useLanguage } from '../theme/language'
import { createIncidentReport, createReport } from '../services'
import type { ChatIntent, Incident } from '../types'
import type { ReportLanguage } from '../types/reports'
import { emitReportReady } from '../utils/notify'
import { poweredByLabel } from '../utils/poweredBy'

interface Props {
  alertId?: string
  /** Called after an AI report is saved as an incident. */
  onReportSaved?: (incident: Incident) => void
}

/**
 * Shared by the side panel and the /assistant page. Real SSE streaming via services/assistant.ts.
 * An incident is created ONLY by the "Create Incident Report" button (never by a chat answer); its state
 * (AI-generated or template) is read from the incident's own `reportMeta` and shown once in the header.
 */
export function ChatView({ alertId, onReportSaved }: Props) {
  const { messages, busy, send, regenerate, stop, loadingHistory, hasMore, loadOlder } = useChatStream(alertId)
  const [language, setLanguage] = useLanguage()
  const [input, setInput] = useState('')
  const [incident, setIncident] = useState<Incident | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const { status } = useAssistantStatus()
  const fadeUp = useFadeUp()
  const endRef = useRef<HTMLDivElement>(null)
  const scroll = useCallback(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [])

  useEffect(() => {
    scroll()
  }, [messages, busy, scroll])

  const submit = (text: string, intent: ChatIntent = 'free') => {
    setInput('')
    void send(text, intent)
  }

  const makeReport = async () => {
    if (!alertId) return
    setSaving(true)
    setSaveError(null)
    try {
      // 1) make sure the incident exists (idempotent), 2) the server builds the structured report AND its PDF version.
      const inc = await createIncidentReport(alertId)
      const item = await createReport(inc.id, language)
      const merged: Incident = {
        ...inc, reportMeta: { aiGenerated: item.aiGenerated, model: item.model, fallback: !item.aiGenerated, reason: item.fallbackReason },
      }
      setIncident(merged)
      onReportSaved?.(merged)
      emitReportReady({ reportId: item.reportId, incidentId: item.incidentId, version: item.version, aiGenerated: item.aiGenerated })
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : 'Failed to save the report.')
    } finally {
      setSaving(false)
    }
  }

  const canReport = Boolean(alertId) && messages.some((m) => m.reportable && !m.streaming)

  return (
    <div className="flex h-full min-h-0 flex-col">
      {incident && <IncidentMarker incident={incident} />}
      <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        {hasMore && (
          <button type="button" onClick={() => void loadOlder()} className="mx-auto block min-h-11 rounded-full border border-line px-3 text-xs text-fg-2 hover:bg-hover">Load earlier messages</button>
        )}
        {loadingHistory && <p className="text-xs text-muted" aria-busy="true">Loading conversation…</p>}
        {messages.length === 0 && !loadingHistory && (
          <div className="space-y-2 text-muted">
            <Sparkles className="text-fg" size={20} aria-hidden />
            <p>{alertId ? `Ask about alert ${alertId}.` : 'Open an alert and use “Analyze with AI” to give the assistant context.'}</p>
            <p className="text-xs">The assistant only advises; a human approves every action. Model predictions can be wrong.</p>
          </div>
        )}
        {messages.map((m) =>
          m.role === 'user' ? (
            <motion.div key={m.id} {...fadeUp} className="ml-auto max-w-[85%] rounded-card btn-primary px-3 py-2">{m.content}</motion.div>
          ) : (
            <motion.div key={m.id} {...fadeUp} className="space-y-2">
              {m.content === '' && m.streaming ? (
                <div className="flex w-fit items-center gap-1.5 rounded-card border border-line bg-surface px-4 py-3" role="status" aria-label="Assistant is typing">
                  <span className="typing-dot" /><span className="typing-dot" /><span className="typing-dot" />
                </div>
              ) : (
                <AssistantBubble m={m} onRegenerate={regenerate} canRegenerate={!busy} />
              )}
            </motion.div>
          ),
        )}
        {saveError && <p role="alert" className="text-xs text-flagged-fg">{saveError}</p>}
        <div ref={endRef} />
      </div>

      <div className="space-y-2 border-t border-line p-3">
        <div className="flex flex-wrap gap-2">
          {QUICK_ACTIONS.map((a) => (
            <button key={a.label} type="button" disabled={busy || !alertId} onClick={() => submit(a.label, a.intent)} className="min-h-11 rounded-full border border-line px-3 text-xs text-fg-2 hover:bg-hover disabled:opacity-50">{a.label}</button>
          ))}
          {alertId && (
            <>
              <select aria-label="Report language" value={language} onChange={(e) => setLanguage(e.target.value as ReportLanguage)} className="min-h-11 glass-ctl px-2 text-xs text-fg">
                <option value="en">EN</option>
                <option value="id">ID</option>
              </select>
              <button type="button" disabled={saving || busy || !canReport} onClick={() => void makeReport()} className="flex min-h-11 items-center gap-2 glass-ctl px-3 text-xs disabled:opacity-50">
                <FilePlus2 size={14} aria-hidden />{saving ? 'Generating report…' : incident ? 'New report version' : 'Create Incident Report'}
              </button>
            </>
          )}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); submit(input) }} className="flex gap-2">
          <input aria-label="Message" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask the assistant…" className="min-h-11 min-w-0 flex-1 glass-ctl px-3 text-fg placeholder:text-muted" />
          {busy ? (
            <button type="button" aria-label="Stop" onClick={stop} className="flex h-11 w-11 shrink-0 items-center justify-center glass-ctl rounded-ctl"><Square size={16} aria-hidden /></button>
          ) : (
            <button type="submit" aria-label="Send" disabled={!input.trim()} className="flex h-11 w-11 shrink-0 items-center justify-center btn-primary rounded-ctl disabled:opacity-50"><Send size={18} aria-hidden /></button>
          )}
        </form>
        <p className="text-center text-[11px] text-muted">{poweredByLabel(status)}</p>
      </div>
    </div>
  )
}
