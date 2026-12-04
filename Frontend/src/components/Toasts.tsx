import { X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { SEVERITY_LABEL } from '../constants'
import { getSettings, subscribeLive } from '../services'
import type { Alert } from '../types'

interface Toast {
  id: string
  alert: Alert
}

const LIFETIME_MS = 8000
const MAX_VISIBLE = 3

/**
 * Shows a toast when a new Critical alert arrives on the live feed.
 * Mounted once in MainLayout. Honors Settings → Notifications → Critical alerts.
 */
export function Toasts() {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nav = useNavigate()
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>())

  const dismiss = useCallback((id: string) => {
    clearTimeout(timers.current.get(id))
    timers.current.delete(id)
    setToasts((t) => t.filter((x) => x.id !== id))
  }, [])

  useEffect(() => {
    const live = timers.current
    const unsubscribe = subscribeLive(({ alert }) => {
      if (!alert || alert.severity !== 'critical') return
      void getSettings().then(({ settings }) => {
        if (!settings.notifications.critical) return
        setToasts((t) => [{ id: alert.id, alert }, ...t.filter((x) => x.id !== alert.id)].slice(0, MAX_VISIBLE))
        live.set(alert.id, setTimeout(() => dismiss(alert.id), LIFETIME_MS))
      })
    })
    return () => {
      unsubscribe()
      live.forEach(clearTimeout)
      live.clear()
    }
  }, [dismiss])

  if (toasts.length === 0) return null
  return (
    <div className="pointer-events-none fixed inset-x-3 bottom-20 z-50 flex flex-col items-end gap-2 md:inset-x-auto md:bottom-4 md:right-4" aria-live="assertive">
      {toasts.map(({ id, alert }) => (
        <div key={id} role="alert" className="pointer-events-auto flex w-full max-w-sm animate-row-in items-start gap-3 rounded-card border border-sev-critical-fg/40 bg-sev-critical-bg p-3 md:w-96">
          <button
            type="button"
            onClick={() => { dismiss(id); nav(`/alerts/${id}`) }}
            className="min-h-11 flex-1 text-left"
          >
            <p className="font-medium text-sev-critical-fg">{SEVERITY_LABEL.critical} alert · {alert.attackClass}</p>
            <p className="num mt-0.5 break-all text-xs text-fg-2">{alert.srcIp} → {alert.dstIp}:{alert.dstPort}</p>
            <p className="mt-1 text-xs text-fg-2">Click to investigate</p>
          </button>
          <button type="button" aria-label="Dismiss notification" onClick={() => dismiss(id)} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-ctl text-fg-2 hover:bg-bg/40">
            <X size={16} aria-hidden />
          </button>
        </div>
      ))}
    </div>
  )
}
