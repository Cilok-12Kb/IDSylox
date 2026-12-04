import type { AssistantReply, Incident } from '../types'
import { alerts, incidents } from '../mocks/alerts'
import { buildAssistantReply, fullReport } from '../mocks/assistantReply'
import { simulate } from './api'

/**
 * Chat with the AI assistant. Backend swap: POST /api/v1/assistant/chat { alertId, message }.
 * The backend calls Gemini (key lives server-side only), runs the sanitizer and validates output.
 * The LLM only advises; it never executes actions.
 */
export const askAssistant = (alertId: string | undefined, message: string): Promise<AssistantReply> =>
  simulate(() => buildAssistantReply(alertId, message))

/**
 * Persist an AI report as an incident. Backend swap: POST /api/v1/incidents { alertId, report }.
 * Mock: mutates the in-memory list so Incidents pages see it during this session.
 */
export const createIncidentReport = (alertId: string, report?: string): Promise<Incident> =>
  simulate(() => {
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
