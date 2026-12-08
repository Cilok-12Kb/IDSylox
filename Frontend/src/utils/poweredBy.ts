import type { AssistantStatus } from '../types'

const PROVIDER_LABEL = { ollama: 'Ollama', gemini: 'Gemini', none: '' } as const

/** "Powered by <provider> (<model>)" + " · runs locally" for Ollama; a plain note when AI is off. */
export function poweredByLabel(status: AssistantStatus | null): string {
  if (!status || !status.configured || status.provider === 'none' || !status.model) return 'Template responses (AI off)'
  const base = `Powered by ${PROVIDER_LABEL[status.provider]} (${status.model})`
  return status.local ? `${base} · runs locally` : base
}
