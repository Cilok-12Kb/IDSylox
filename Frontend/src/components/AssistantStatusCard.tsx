import { useAssistantStatus } from '../hooks/useAssistantStatus'
import type { AssistantStatus } from '../types'
import { fallbackText } from '../utils/fallbackReasons'

const row = 'flex items-center justify-between gap-3 border-b border-line py-2 last:border-0'
const PROVIDER = { none: 'None (templates only)', ollama: 'Ollama (local)', gemini: 'Gemini (cloud)' } as const

function Pill({ ok, children }: { ok: boolean; children: string }) {
  return (
    <span className={`rounded-full px-3 py-1 text-xs font-medium ${ok ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}>
      {children}
    </span>
  )
}

function availability(s: AssistantStatus): { ok: boolean; text: string } {
  if (!s.configured) return { ok: false, text: s.provider === 'none' ? 'Off' : 'Not configured' }
  if (s.available === null) return { ok: true, text: 'Unknown' }
  if (s.available) return { ok: true, text: 'Available' }
  return { ok: false, text: s.unavailableReason === 'model_missing' ? 'Model not installed' : 'Unreachable' }
}

/** Read-only status of the AI assistant. Provider, model and limits are changed in Backend/.env only. */
export function AssistantStatusCard() {
  const { status, loading, error } = useAssistantStatus()
  if (loading) return <p className="text-muted" aria-busy="true">Checking assistant status…</p>
  if (error || !status) return <p role="alert" className="text-flagged-fg">Could not load the assistant status.</p>
  const av = availability(status)
  return (
    <div className="space-y-3">
      <dl>
        <div className={row}><dt className="text-fg-2">Provider (LLM_PROVIDER)</dt><dd className="num text-fg">{PROVIDER[status.provider]}</dd></div>
        <div className={row}><dt className="text-fg-2">Model</dt><dd className="num text-fg">{status.model ?? '—'}</dd></div>
        <div className={row}><dt className="text-fg-2">Configured</dt><dd><Pill ok={status.configured}>{status.configured ? 'Yes' : 'No'}</Pill></dd></div>
        <div className={row}><dt className="text-fg-2">Availability</dt><dd><Pill ok={av.ok}>{av.text}</Pill></dd></div>
      </dl>
      {status.lastError && (
        <p role="status" className="rounded-ctl bg-flagged-bg px-3 py-2 text-xs text-flagged-fg">
          Last error: {fallbackText(status.lastError.reason)} <span className="num">({status.lastError.at}{status.lastError.retryAt ? `, retry after ${status.lastError.retryAt}` : ''})</span>
        </p>
      )}
      <details className="text-xs text-fg-2">
        <summary className="min-h-8 cursor-pointer">Effective configuration (read-only)</summary>
        <pre className="num mt-2 max-h-56 overflow-auto rounded-ctl border border-line p-3">{JSON.stringify(status.effectiveConfig, null, 2)}</pre>
      </details>
      <p className="text-xs text-muted">
        Read-only. Change <span className="num">LLM_PROVIDER</span>, the model and the limits in <span className="num">Backend/.env</span>, then restart the backend.
        When the AI is off or unavailable, the assistant shows template answers.
      </p>
      <p className="rounded-ctl border border-line px-3 py-2 text-xs text-fg-2">{status.privacy}</p>
    </div>
  )
}
