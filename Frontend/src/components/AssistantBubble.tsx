import { RefreshCw, TriangleAlert } from 'lucide-react'
import type { ChatIntent, ChatMessage } from '../types'
import { fallbackHint, fallbackText } from '../utils/fallbackReasons'
import { Markdown } from './Markdown'

export interface Msg extends ChatMessage {
  streaming?: boolean
  reportable?: boolean
  /** Template answer because the AI was unavailable. */
  fallback?: boolean
  /** Why the template was used (drives the friendly banner). */
  reason?: string | null
  model?: string | null
  /** Served from the answer cache. */
  cached?: boolean
  /** The model mentioned an IP outside the lab network / alert context. */
  outOfScopeIp?: boolean
  /** The answer hit the token limit and was cut off. */
  truncated?: boolean
  /** Intent the answer was asked with (used by Regenerate). */
  intent?: ChatIntent
  /** The question text (used by Regenerate). */
  question?: string
  /** Stream ended with an error event or a network failure (partial text kept). */
  failed?: string
  stopped?: boolean
}

export const TRUNCATED_NOTE = 'Response was cut off — ask to continue'
export const FALLBACK_BANNER = 'AI unavailable — showing template response'
export const CACHED_LABEL = 'cached'

interface Props {
  m: Msg
  onRegenerate?: (m: Msg) => void
  canRegenerate?: boolean
}

export function AssistantBubble({ m, onRegenerate, canRegenerate }: Props) {
  const hint = m.fallback ? fallbackHint(m.reason, m.model) : null
  return (
    <div className="max-w-[95%] rounded-card border border-line bg-surface px-3 py-2">
      {m.fallback && (
        <div role="status" className="mb-2 rounded-ctl bg-flagged-bg px-2 py-1 text-xs text-flagged-fg">
          <p className="flex items-center gap-1.5"><TriangleAlert size={14} aria-hidden />{fallbackText(m.reason)}</p>
          {hint && <p className="num mt-0.5 pl-5">{hint}</p>}
        </div>
      )}
      <Markdown source={m.content} />
      {m.streaming && <span className="caret-blink ml-0.5 inline-block h-4 w-1.5 bg-fg align-middle" aria-hidden />}
      {m.stopped && <p className="mt-1 text-xs text-muted">Stopped.</p>}
      {m.truncated && (
        <p role="note" className="mt-2 flex items-center gap-1.5 text-xs text-flagged-fg">
          <TriangleAlert size={14} aria-hidden />{TRUNCATED_NOTE}
        </p>
      )}
      {m.failed && (
        <p role="alert" className="mt-2 flex items-center gap-1.5 text-xs text-flagged-fg">
          <TriangleAlert size={14} aria-hidden />Assistant error: {m.failed}
        </p>
      )}
      {m.outOfScopeIp && (
        <p role="note" className="mt-2 flex items-center gap-1.5 text-xs text-flagged-fg">
          <TriangleAlert size={14} aria-hidden />This answer mentions an IP address outside the lab network or the alert context. Verify before acting.
        </p>
      )}
      {(m.cached || (canRegenerate && !m.streaming && !m.fallback && m.intent && m.intent !== 'free')) && (
        <p className="mt-2 flex items-center gap-2 text-xs text-muted">
          {m.cached && <span className="rounded-full border border-line px-2 py-0.5">{CACHED_LABEL}</span>}
          {canRegenerate && onRegenerate && m.intent && m.intent !== 'free' && !m.streaming && (
            <button type="button" onClick={() => onRegenerate(m)} className="flex min-h-8 items-center gap-1 text-fg-2 hover:text-fg" aria-label="Regenerate">
              <RefreshCw size={12} aria-hidden />Regenerate
            </button>
          )}
        </p>
      )}
    </div>
  )
}
