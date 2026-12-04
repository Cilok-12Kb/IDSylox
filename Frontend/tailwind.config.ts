import type { Config } from 'tailwindcss'
import plugin from 'tailwindcss/plugin.js'
import { classColors } from './src/constants/classes.ts'
import { accent, backdrop, colors, glass, motionTokens } from './src/theme/tokens.ts'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: colors.bg,
        panel: colors.panel,
        surface: colors.surface,
        line: colors.border,
        hover: colors.hover,
        active: colors.active,
        solid: colors.solid,
        grid: colors.grid,
        fg: { DEFAULT: colors.fg, 2: colors.fg2 },
        muted: colors.muted,
        dim: colors.dim,
        benign: colors.benign,
        accent: { DEFAULT: colors.accent, fg: colors.accentFg, from: accent.from, to: accent.to },
        sev: {
          'critical-fg': colors.sev.critical.fg,
          'critical-bg': colors.sev.critical.bg,
          'high-fg': colors.sev.high.fg,
          'high-bg': colors.sev.high.bg,
          'medium-fg': colors.sev.medium.fg,
          'medium-bg': colors.sev.medium.bg,
          'low-fg': colors.sev.low.fg,
          'low-bg': colors.sev.low.bg,
        },
        ok: { fg: colors.ok.fg, bg: colors.ok.bg },
        flagged: { fg: colors.flagged.fg, bg: colors.flagged.bg },
        cls: classColors,
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['"Space Grotesk"', 'Inter', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      backgroundImage: {
        'accent-grad': `linear-gradient(135deg, ${accent.from}, ${accent.to})`,
        'accent-grad-solid': `linear-gradient(135deg, ${accent.solidFrom}, ${accent.solidTo})`,
      },
      boxShadow: {
        glass: glass.shadow,
        'glow-critical': glass.glowCritical,
        'glow-high': glass.glowHigh,
      },
      keyframes: {
        dash: { to: { strokeDashoffset: '-16' } },
        'row-in': {
          '0%': { opacity: '0', transform: 'translateY(-8px)', backgroundColor: colors.panel },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      animation: {
        'row-in': 'row-in 600ms ease-out',
        dash: 'dash 1.2s linear infinite',
        'dash-fast': 'dash 0.45s linear infinite',
        shimmer: 'shimmer 1.6s cubic-bezier(0.22, 1, 0.36, 1) infinite',
      },
      borderRadius: { card: glass.radiusCard, ctl: glass.radiusCtl },
    },
  },
  plugins: [
    // Emit tokens as CSS variables so index.css reads the same source (no second token system).
    plugin(({ addBase }) => {
      addBase({
        ':root': {
          '--bg-base': backdrop.base,
          '--glow-1': backdrop.glow1,
          '--glow-2': backdrop.glow2,
          '--glow-3': backdrop.glow3,
          '--tint-cyan': backdrop.tintCyan,
          '--tint-violet': backdrop.tintViolet,
          '--accent-from': accent.from,
          '--accent-to': accent.to,
          '--accent-solid-from': accent.solidFrom,
          '--accent-solid-to': accent.solidTo,
          '--accent-glow-from': accent.glowFrom,
          '--accent-glow-to': accent.glowTo,
          '--dur-fast': `${motionTokens.fast}ms`,
          '--dur-base': `${motionTokens.base}ms`,
          '--dur-slow': `${motionTokens.slow}ms`,
          '--ease': `cubic-bezier(${motionTokens.ease.join(',')})`,
          '--grid-line': backdrop.grid,
          '--glass-1-bg': glass.l1.bg,
          '--glass-1-blur': glass.l1.blur,
          '--glass-1-border': glass.l1.border,
          '--glass-2-bg': glass.l2.bg,
          '--glass-2-blur': glass.l2.blur,
          '--glass-2-border': glass.l2.border,
          '--glass-3-bg': glass.l3.bg,
          '--glass-3-blur': glass.l3.blur,
          '--glass-3-border': glass.l3.border,
          '--glass-pop-bg': glass.pop,
          '--glass-highlight': glass.highlight,
          '--glass-shadow': glass.shadow,
          '--glass-solid': glass.solid,
          '--glass-focus': glass.focus,
          '--radius-card': glass.radiusCard,
          '--radius-ctl': glass.radiusCtl,
        },
      })
    }),
  ],
} satisfies Config
