/** GET /assistant/status. Never contains an API key or a secret. */
export type LlmProviderName = 'none' | 'ollama' | 'gemini'

export interface AssistantStatus {
  provider: LlmProviderName
  model: string | null
  configured: boolean
  enabled: boolean
  /** null = not applicable / unknown; false = provider configured but not reachable or model missing. */
  available: boolean | null
  unavailableReason: string | null
  local: boolean
  privacy: string
  effectiveConfig: Record<string, unknown>
  lastError: { reason: string; at: string; retryAt: string | null } | null
}

export type FallbackReason =
  | 'disabled'
  | 'not_configured'
  | 'local_unavailable'
  | 'model_missing'
  | 'busy'
  | 'timeout'
  | 'quota'
  | 'upstream_error'
  | 'auth_error'
  | 'blocked'
  | 'invalid_output'

/** Server-Sent Events from POST /assistant/chat. */
export type AssistantEvent =
  | { type: 'delta'; text: string }
  | {
      type: 'done'
      messageId: string
      fallback: boolean
      reason: FallbackReason | null
      reportable: boolean
      model: string | null
      provider: LlmProviderName | null
      local: boolean
      outOfScopeIpDetected: boolean
      /** The answer hit the token limit and was cut off. */
      truncated: boolean
      /** Served from the 15-minute answer cache (no model call). */
      cached: boolean
      retryAfter: number | null
    }
  | { type: 'error'; code: string; message: string }

