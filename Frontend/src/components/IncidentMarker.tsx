import { Link } from 'react-router-dom'
import type { Incident } from '../types'

export const AI_MARK = 'AI-generated'
export const TEMPLATE_MARK = 'template'

/** Header line of the chat panel: shown ONCE, only after the "Create Incident Report" button created an incident. */
export function IncidentMarker({ incident }: { incident: Incident }) {
  const template = incident.reportMeta?.fallback === true || incident.reportMeta?.aiGenerated === false
  return (
    <p role="status" className="num border-b border-line px-4 py-2 text-xs text-ok-fg">
      Incident <Link to={`/incidents/${incident.id}`} className="underline">{incident.id}</Link> exists ·{' '}
      {template ? TEMPLATE_MARK : AI_MARK}
    </p>
  )
}
