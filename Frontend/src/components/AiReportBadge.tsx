import { Sparkles, TriangleAlert } from 'lucide-react'
import type { Incident } from '../types'

export const AI_BADGE = 'AI-generated — review before use'

/** Badge + body of an AI incident report. Template fallbacks are labelled as such, not as AI output. */
export function AiReportBadge({ incident }: { incident: Incident }) {
  const meta = incident.reportMeta
  if (incident.source !== 'ai_report') return null
  if (meta?.fallback) {
    return (
      <p role="status" className="inline-flex items-center gap-1.5 rounded-full bg-flagged-bg px-3 py-1 text-xs font-medium text-flagged-fg">
        <TriangleAlert size={14} aria-hidden />AI unavailable — template report{meta.reason ? ` (${meta.reason})` : ''}
      </p>
    )
  }
  return (
    <p className="inline-flex items-center gap-1.5 rounded-full bg-flagged-bg px-3 py-1 text-xs font-medium text-flagged-fg">
      <Sparkles size={14} aria-hidden />{AI_BADGE}{meta?.model ? ` · ${meta.model}` : ''}
    </p>
  )
}
