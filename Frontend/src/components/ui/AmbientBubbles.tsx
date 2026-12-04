import { useEffect, useRef } from 'react'
import { effects } from '../../theme/effects'

const A = effects.ambient

interface Bubble {
  x: number
  y: number
  r: number
  speed: number
  swayAmp: number
  swayFreq: number
  phase: number
  tint: string | null
  /** 0..1 progress used for the fade/grow near the top; recomputed every frame. */
  alpha: number
}

const rand = (a: number, b: number) => a + Math.random() * (b - a)

function hexToRgb(hex: string): string {
  const n = parseInt(hex.slice(1), 16)
  return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`
}

/**
 * Glass bubbles drifting upward. ONE canvas, drawn with requestAnimationFrame:
 * - capped at 30 fps, devicePixelRatio <= 2, paused when the tab is hidden, follows window resize
 * - no DOM per bubble, no backdrop-filter
 * - `still` = static frame (reduced motion): bubbles are drawn once and never move
 * Sits behind every panel (the Backdrop is z -10), so it only shows faintly through the glass blur.
 */
export function AmbientBubbles({ still = false }: { still?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return

    let w = 0
    let h = 0
    let dpr = 1
    let bubbles: Bubble[] = []
    let raf = 0
    let last = 0
    const frameMs = 1000 / A.fpsCap

    const make = (fromBottom: boolean): Bubble => {
      const r = rand(A.sizeMin, A.sizeMax) / 2
      // larger bubbles rise a little faster
      const speed = A.speedMin + (A.speedMax - A.speedMin) * ((r * 2 - A.sizeMin) / (A.sizeMax - A.sizeMin)) * rand(0.6, 1)
      return {
        x: rand(0, w),
        y: fromBottom ? h + r + rand(0, h * 0.3) : rand(0, h),
        r,
        speed,
        swayAmp: rand(A.swayAmp[0], A.swayAmp[1]),
        swayFreq: rand(A.swayFreq[0], A.swayFreq[1]),
        phase: rand(0, Math.PI * 2),
        tint: Math.random() < A.tintShare ? hexToRgb(A.tints[Math.random() < 0.5 ? 0 : 1]) : null,
        alpha: 1,
      }
    }

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, A.dprMax)
      w = window.innerWidth
      h = window.innerHeight
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      canvas.style.width = `${w}px`
      canvas.style.height = `${h}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      const count = w < A.mobileBelowPx ? A.countMobile : A.countDesktop
      bubbles = Array.from({ length: count }, () => make(false))
    }

    const draw = (t: number) => {
      ctx.clearRect(0, 0, w, h)
      for (const b of bubbles) {
        // 0 at the very top .. 1 at the start of the fade zone
        const climbed = b.y / h
        const k = Math.min(1, Math.max(0, climbed / A.fadeZone))
        const alpha = still ? 1 : k
        const scale = 1 + (1 - k) * A.growBy
        const x = b.x + (still ? 0 : Math.sin(t / 1000 * b.swayFreq + b.phase) * b.swayAmp)
        const r = b.r * scale
        const rgb = b.tint ?? '255,255,255'
        const g = ctx.createRadialGradient(x, b.y, r * 0.15, x, b.y, r)
        g.addColorStop(0, `rgba(${rgb},${A.centerAlpha * alpha})`)
        g.addColorStop(1, `rgba(${rgb},${A.edgeAlpha * alpha})`)
        ctx.beginPath()
        ctx.arc(x, b.y, r, 0, Math.PI * 2)
        ctx.fillStyle = g
        ctx.fill()
        ctx.lineWidth = 1
        ctx.strokeStyle = `rgba(${rgb},${A.edgeAlpha * 0.9 * alpha})`
        ctx.stroke()
        // small white highlight, upper left
        ctx.beginPath()
        ctx.arc(x - r * 0.38, b.y - r * 0.38, Math.max(1, r * 0.16), 0, Math.PI * 2)
        ctx.fillStyle = `rgba(255,255,255,${A.highlightAlpha * alpha})`
        ctx.fill()
      }
    }

    const step = (t: number) => {
      raf = requestAnimationFrame(step)
      if (t - last < frameMs) return
      const dt = Math.min(0.1, (t - last) / 1000)
      last = t
      for (let i = 0; i < bubbles.length; i++) {
        const b = bubbles[i]
        b.y -= b.speed * dt
        if (b.y < -b.r * 2) bubbles[i] = make(true)
      }
      draw(t)
    }

    const start = () => {
      if (raf || still) return
      last = 0
      raf = requestAnimationFrame(step)
    }
    const stop = () => {
      cancelAnimationFrame(raf)
      raf = 0
    }
    const onVisibility = () => (document.hidden ? stop() : start())

    resize()
    draw(0)
    start()
    window.addEventListener('resize', resize)
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      stop()
      window.removeEventListener('resize', resize)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [still])

  return <canvas ref={ref} className="absolute inset-0" aria-hidden />
}
