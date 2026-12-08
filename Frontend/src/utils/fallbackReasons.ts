import type { FallbackReason } from '../types'

/** Friendly banner text per fallback reason (the server only sends the code). */
export const FALLBACK_TEXT: Record<FallbackReason, string> = {
  disabled: 'AI is turned off — showing a template answer',
  not_configured: 'AI is not configured — showing a template answer',
  local_unavailable: 'Local AI (Ollama) is not running — showing a template answer',
  model_missing: 'The local model is not installed — showing a template answer',
  busy: 'The local AI is busy with another request — showing a template answer',
  timeout: 'The AI took too long to respond — showing a template answer',
  quota: 'AI quota reached — showing a template answer',
  upstream_error: 'AI unavailable — showing template response',
  auth_error: 'The AI rejected the credentials — showing a template answer',
  blocked: 'The AI response was blocked or empty — showing a template answer',
  invalid_output: 'The AI returned an invalid report — showing a template answer',
}

export const DEFAULT_FALLBACK = 'AI unavailable — showing template response'

export function fallbackText(reason: string | null | undefined): string {
  return (reason && FALLBACK_TEXT[reason as FallbackReason]) || DEFAULT_FALLBACK
}

/** Extra hint shown under the banner (what the analyst can do). */
export function fallbackHint(reason: string | null | undefined, model?: string | null): string | null {
  if (reason === 'model_missing') return `Run: ollama pull ${model ?? '<model>'}`
  if (reason === 'local_unavailable') return 'Start Ollama (it listens on 127.0.0.1:11434) and try again.'
  return null
}
