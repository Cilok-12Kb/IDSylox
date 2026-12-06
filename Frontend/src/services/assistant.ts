import type { AssistantReply, Incident } from '../types'
import { alerts, incidents } from '../mocks/alerts'
import { buildAssistantReply, fullReport } from '../mocks/assistantReply'
import { simulate } from './api'
import { USE_MOCK, request } from './http'

/**
 * Chat with the AI assistant: POST /assistant/chat { alertId, message }.
 * In B1 the backend answers with a mock; Gemini (server-side only) arrives in a later phase.
 * The assistant only advises; it never executes actions.
 */
export const askAssistant = (alertId: string | undefined, message: string): Promise<AssistantReply> =>
  USE_MOCK
    ? simulate(() => buildAssistantReply(alertId, message))
    : request<AssistantReply>('/assistant/chat', { method: 'POST', body: { alertId, message } })

/** Persist an AI report as an incident: POST /incidents { alertId, report }. */
export const createIncidentReport = (alertId: string, report?: string): Promise<Incident> =>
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
        }
        incidents.unshift(incident)
        return incident
      })
    : request<Incident>('/incidents', { method: 'POST', body: { alertId, report } })
