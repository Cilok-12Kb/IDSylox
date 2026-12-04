import type { Severity } from '../types'

/** Ordered most → least severe. */
export const SEVERITIES: readonly Severity[] = ['critical', 'high', 'medium', 'low']

export const SEVERITY_LABEL: Record<Severity, string> = {
  critical: 'Critical',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

export const SEVERITY_RANK: Record<Severity, number> = { critical: 4, high: 3, medium: 2, low: 1 }

/** Pill badge (text + background), PRD §11.2. */
export const SEVERITY_BADGE: Record<Severity, string> = {
  critical: 'bg-sev-critical-bg text-sev-critical-fg',
  high: 'bg-sev-high-bg text-sev-high-fg',
  medium: 'bg-sev-medium-bg text-sev-medium-fg',
  low: 'bg-sev-low-bg text-sev-low-fg',
}

/** Text-only color. */
export const SEVERITY_TEXT: Record<Severity, string> = {
  critical: 'text-sev-critical-fg',
  high: 'text-sev-high-fg',
  medium: 'text-sev-medium-fg',
  low: 'text-sev-low-fg',
}
