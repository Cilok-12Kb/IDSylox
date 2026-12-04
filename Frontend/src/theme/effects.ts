import { accent } from './tokens'

/**
 * Every tunable of the bubble / water effects lives here (count, size, speed, opacity).
 * Colors come from tokens.ts (accent) so nothing is hard-coded elsewhere.
 */
export const effects = {
  /** Ambient bubbles: ONE <canvas> behind everything. */
  ambient: {
    countDesktop: 20,
    countMobile: 14,
    mobileBelowPx: 768,
    sizeMin: 6,
    sizeMax: 60,
    /** px per second (small bubbles are slower, large ones a bit faster). */
    speedMin: 14,
    speedMax: 44,
    /** Horizontal sway: amplitude in px and angular speed (rad/s). */
    swayAmp: [6, 22] as const,
    swayFreq: [0.25, 0.6] as const,
    /** Fraction of the climb (from the top) in which a bubble grows and fades out. */
    fadeZone: 0.22,
    growBy: 0.35,
    fpsCap: 30,
    dprMax: 2,
    /** Share of bubbles tinted cyan/violet. */
    tintShare: 0.2,
    tints: [accent.from, accent.to] as const,
    edgeAlpha: 0.18,
    centerAlpha: 0.015,
    highlightAlpha: 0.55,
  },
  /** Live-data bubbles inside the traffic card. */
  live: {
    maxActive: 30,
    sizeBenign: [6, 11] as const,
    sizeMalicious: [8, 14] as const,
    sizeCritical: [15, 20] as const,
    riseMs: [2400, 3600] as const,
    popMs: 380,
    sparks: 6,
    sparkDistance: 16,
  },
  /** Ripple on click. */
  ripple: {
    durationMs: 500,
    alpha: 0.28,
    primaryFrom: accent.from,
    primaryTo: accent.to,
  },
  /** Liquid fill gauges. */
  liquid: {
    waveAmp: 3.2,
    waveSlowMs: 6800,
    waveFastMs: 4300,
    riseMs: 800,
    bubbles: 4,
  },
  /** Gooey "Live" indicator. */
  goo: {
    blur: 2.2,
    loopMs: 4200,
  },
} as const
