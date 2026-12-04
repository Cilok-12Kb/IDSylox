/**
 * Design tokens (PRD §11.2). Single source of truth for colors:
 * consumed by tailwind.config.ts and by chart code (Recharts needs raw values).
 * Components must use Tailwind classes or these exports — never literal hex.
 */
export const colors = {
  bg: '#0B0F14',
  panel: '#0F141B',
  surface: '#121821',
  border: '#1E2733',
  fg: '#E6EDF3',
  fg2: '#C9D4E0',
  muted: '#8B98A8',
  accent: '#38BDF8',
  accentFg: '#04121C',
  sev: {
    critical: { fg: '#FCA5A5', bg: '#3B1D1D' },
    high: { fg: '#FDBA74', bg: '#3A2414' },
    medium: { fg: '#FDE68A', bg: '#33300F' },
    low: { fg: '#93C5FD', bg: '#15263D' },
  },
  ok: { fg: '#6EE7B7', bg: '#10291F' },
  flagged: { fg: '#FDBA74', bg: '#3A2414' },
} as const
