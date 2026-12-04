/**
 * Design tokens, monochrome glass theme. Single source of truth:
 * consumed by tailwind.config.ts (which also emits them as CSS variables on :root,
 * read by index.css) and by chart code (Recharts needs raw values).
 * Components must use Tailwind classes or these exports, never literal hex.
 */
export const colors = {
  bg: '#050505',
  // Translucent fills WITHOUT backdrop blur (inputs, chips, hover, table headers).
  panel: 'rgba(255,255,255,0.08)',
  surface: 'rgba(255,255,255,0.06)',
  border: 'rgba(255,255,255,0.12)',
  hover: 'rgba(255,255,255,0.04)',
  active: 'rgba(255,255,255,0.10)',
  solid: '#18181B',
  grid: 'rgba(255,255,255,0.08)',
  fg: '#FAFAFA',
  // fg = primary, fg2 = table/cell text, muted = secondary (#A1A1AA, AA on glass), dim = placeholders/axis labels.
  fg2: '#D4D4D8',
  muted: '#A1A1AA',
  dim: '#71717A',
  accent: '#FAFAFA',
  accentFg: '#0A0A0A',
  benign: '#D4D4D8',
  sev: {
    critical: { fg: '#FCA5A5', bg: '#3B1D1D' },
    high: { fg: '#FDBA74', bg: '#3A2414' },
    medium: { fg: '#FDE68A', bg: '#33300F' },
    low: { fg: '#93C5FD', bg: '#15263D' },
  },
  ok: { fg: '#6EE7B7', bg: '#10291F' },
  flagged: { fg: '#FDBA74', bg: '#3A2414' },
  /**
   * Data colors (Flow-as-Image canvas, confusion-matrix heatmap).
   * Deliberately NOT part of the theme: they are data, not decoration.
   */
  data: {
    base: '#38BDF8',
    bg: '#0F141B',
    edge: '#0B0F14',
    hover: '#E6EDF3',
    textDark: '#04121C',
    textLight: '#C9D4E0',
  },
} as const

/** Glass surfaces. Emitted as CSS variables by tailwind.config.ts. */
export const glass = {
  l1: { bg: 'rgba(255,255,255,0.06)', blur: '20px', border: 'rgba(255,255,255,0.12)' },
  l2: { bg: 'rgba(255,255,255,0.08)', blur: '24px', border: 'rgba(255,255,255,0.16)' },
  l3: { bg: 'rgba(12,12,12,0.65)', blur: '28px', border: 'rgba(255,255,255,0.18)' },
  // Near-opaque popover for floating UI that sits INSIDE another blurred surface
  // (nested backdrop-filter cannot see the page, so it would not blur anything).
  pop: 'rgba(12,12,12,0.94)',
  highlight: 'linear-gradient(rgba(255,255,255,0.14), transparent 40%)',
  shadow: '0 10px 40px rgba(0,0,0,0.5)',
  solid: '#18181B',
  radiusCard: '16px',
  radiusCtl: '10px',
  focus: 'rgba(255,255,255,0.5)',
  glowCritical: '0 0 14px rgba(252,165,165,0.28)',
  glowHigh: '0 0 14px rgba(253,186,116,0.24)',
} as const

/** Ambient background behind all glass. */
export const backdrop = {
  base: '#050505',
  glow1: 'rgba(255,255,255,0.14)',
  glow2: 'rgba(82,82,91,0.35)',
  glow3: 'rgba(255,255,255,0.08)',
  grid: 'rgba(255,255,255,0.035)',
  // Faint colored lights so the glass picks up a subtle tint. Black stays dominant.
  tintCyan: 'rgba(34,211,238,0.10)',
  tintViolet: 'rgba(167,139,250,0.10)',
} as const

/**
 * Accent gradient cyan -> violet. Rules:
 * - bright (from/to): glow, gradient borders, active indicators, focus, LARGE text (>= 24px), progress.
 * - solid (solidFrom/solidTo): ONLY as the background of primary buttons (white text, contrast >= 4.5:1).
 * - never a flat dot; never small text. Data colors (classes, severity, colors.data) are unaffected.
 */
export const accent = {
  from: '#22D3EE',
  to: '#A78BFA',
  solidFrom: '#0E7490',
  solidTo: '#6D28D9',
  glowFrom: 'rgba(34,211,238,0.35)',
  glowTo: 'rgba(167,139,250,0.35)',
} as const

/** Motion tokens (ms) and easing, shared by CSS variables and the motion library. */
export const motionTokens = {
  fast: 150,
  base: 220,
  slow: 400,
  ease: [0.22, 1, 0.36, 1],
} as const
