import type {
  AssistantEvent, AssistantStatus, ChatIntent, FallbackReason, HistoryPage, Incident,
} from '../types'
import { getLanguage, type AppLanguage } from '../theme/language'
import { alerts, incidents } from '../mocks/alerts'
import { buildAssistantReply, fullReport } from '../mocks/assistantReply'
import { simulate } from './api'
import { API_URL, ApiError, USE_MOCK, handleUnauthorized, request } from './http'
import { readSse } from './sse'

type DoneEvent = Extract<AssistantEvent, { type: 'done' }>

/** GET /assistant/status — { enabled, model, configured }. Never contains the key. */
export const getAssistantStatus = (): Promise<AssistantStatus> =>
  USE_MOCK
    ? simulate(() => ({
        provider: 'none' as const, model: null, configured: false, enabled: false, available: null,
        unavailableReason: null, local: false, privacy: 'AI is off: only template answers are shown.',
        effectiveConfig: {}, lastError: null,
      }))
    : request<AssistantStatus>('/assistant/status')

async function* mockStream(alertId: string | undefined, message: string): AsyncGenerator<AssistantEvent> {
  const r = buildAssistantReply(alertId, message)
  const words = r.message.content.split(/(\s+)/)
  for (let i = 0; i < words.length; i += 8) {
    await new Promise((res) => setTimeout(res, 20))
    yield { type: 'delta', text: words.slice(i, i + 8).join('') }
  }
  yield {
    type: 'done', messageId: r.message.id, fallback: true, reason: 'disabled' as FallbackReason,
    reportable: r.reportable, model: null, provider: null, local: false, outOfScopeIpDetected: false,
    truncated: false, cached: false, retryAfter: null,
  }
}

async function errorText(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: unknown }
    if (typeof data.detail === 'string') return data.detail
  } catch {
    /* non-JSON error body */
  }
  return res.statusText || `HTTP ${res.status}`
}

/**
 * Chat with the AI assistant: POST /assistant/chat { alertId, message } answers with Server-Sent Events
 * (`delta` → `done` | `error`). Abort the signal to stop. The assistant only advises; it never executes actions.
 * HTTP errors (401, 404, 429) are thrown before any event is yielded.
 */
export async function* streamAssistant(
  alertId: string | undefined,
  message: string,
  signal?: AbortSignal,
  intent: ChatIntent = 'free',
  regenerate = false,
  language: AppLanguage = getLanguage(),
): AsyncGenerator<AssistantEvent> {
  if (USE_MOCK) {
    yield* mockStream(alertId, message)
    return
  }
  const res = await fetch(`${API_URL}/assistant/chat`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ alertId, message, intent, regenerate, language }),
    signal,
  })
  if (res.status === 401) handleUnauthorized()
  if (!res.ok || !res.body) throw new ApiError(res.status, await errorText(res))
  const dev = import.meta.env.DEV
  let nDelta = 0
  let nChars = 0
  for await (const frame of readSse(res.body)) {
    if (dev && frame.event === 'done') {
      // Dev only, metadata only (never the text): compare with the server log "gemini stream selesai ... deltas= chars=".
      console.info(`[assistant] received deltas=${nDelta} chars=${nChars}`)
    }
    let data: Record<string, unknown>
    try {
      data = JSON.parse(frame.data) as Record<string, unknown>
    } catch {
      yield { type: 'error', code: 'internal', message: 'Malformed response from the server.' }
      return
    }
    if (frame.event === 'delta') {
      const text = String(data.text ?? '')
      nDelta += 1
      nChars += text.length
      yield { type: 'delta', text }
    }
    else if (frame.event === 'done') yield { type: 'done', ...(data as Omit<DoneEvent, 'type'>) }
    else if (frame.event === 'error') {
      yield { type: 'error', code: String(data.code ?? 'internal'), message: String(data.message ?? 'Assistant error') }
    }
  }
}

/**
 * GET /assistant/history — the logged-in user's stored thread for one alert (oldest first). Pass the `seq` of the
 * oldest loaded message as `before` for the previous page. Mock mode has no stored history.
 */
export const getAssistantHistory = (alertId: string | undefined, before?: number, limit = 50): Promise<HistoryPage> =>
  USE_MOCK
    ? Promise.resolve({ alertId: alertId ?? null, messages: [], hasMore: false })
    : request<HistoryPage>('/assistant/history', { query: { alertId, before, limit } })

/**
 * Persist an incident report: POST /incidents { alertId, report?, generate? }.
 * `generate: true` asks the server for a structured Gemini report (template fallback when AI is unavailable).
 */
export const createIncidentReport = (alertId: string, report?: string, generate = false): Promise<Incident> =>
  USE_MOCK
    ? simulate(() => {
        const a = alerts.find((x) => x.id === alertId)
        if (!a) throw new Error(`Alert ${alertId} not found`)
        const existing = incidents.find((i) => i.source === 'ai_report' && i.alertIds.includes(alertId))
        if (existing) return existing
        const parent = a.incidentId ? incidents.find((i) => i.id === a.incidentId) : undefined
        const incident: Incident = {
          id: `INC-${String(incidents.length + 1).padStart(4, '0')}`,
          title: `[AI report] ${a.attackClass} from ${a.srcIp} against ${a.dstIp}`,
          attackClass: a.attackClass,
          severity: a.severity,
          status: 'open',
          srcIp: a.srcIp,
          dstIp: a.dstIp,
          startedAt: a.timestamp,
          endedAt: a.timestamp,
          alertIds: [a.id],
          alertCount: 1,
          mitre: parent?.mitre ?? [],
          summary: `AI-generated report for ${a.id}. Requires analyst review.`,
          source: 'ai_report',
          report: report ?? fullReport(a),
          reportData: null,
          reportMeta: { aiGenerated: false, model: null, fallback: true, reason: 'disabled' },
        }
        incidents.unshift(incident)
        return incident
      })
    : request<Incident>('/incidents', { method: 'POST', body: { alertId, report, generate } })
