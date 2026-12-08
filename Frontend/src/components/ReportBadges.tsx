import { fallbackText } from '../utils/fallbackReasons'
import type { ReportMetaItem } from '../types/reports'

const AI_TAG = 'AI-generated'
const TEMPLATE_TAG = 'Template'

/** AI-generated (review before use) or Template (why the AI was unavailable). */
export function ReportKindBadge({ r }: { r: Pick<ReportMetaItem, 'aiGenerated' | 'fallbackReason'> }) {
  if (r.aiGenerated) {
    return <span className="rounded-full bg-flagged-bg px-2 py-0.5 text-[11px] font-medium text-flagged-fg" title="AI-generated — review before use">{AI_TAG}</span>
  }
  return <span className="rounded-full border border-line px-2 py-0.5 text-[11px] text-fg-2" title={fallbackText(r.fallbackReason)}>{TEMPLATE_TAG}</span>
}

