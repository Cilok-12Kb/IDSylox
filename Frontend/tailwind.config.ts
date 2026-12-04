import type { Config } from 'tailwindcss'
import { classColors } from './src/constants/classes.ts'
import { colors } from './src/theme/tokens.ts'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: colors.bg,
        panel: colors.panel,
        surface: colors.surface,
        line: colors.border,
        fg: { DEFAULT: colors.fg, 2: colors.fg2 },
        muted: colors.muted,
        accent: { DEFAULT: colors.accent, fg: colors.accentFg },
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
      },
      borderRadius: { card: '14px', ctl: '10px' },
    },
  },
  plugins: [],
} satisfies Config
