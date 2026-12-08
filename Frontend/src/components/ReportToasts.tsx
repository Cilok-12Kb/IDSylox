import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { onReportReady, reportReadyText, type ReportReadyEvent } from '../utils/notify'

const LIFETIME_MS = 10000

/** "Report INC-0002 v1 ready — Open": opens /reports/:reportId. Mounted once in MainLayout. */
export function ReportToasts() {
  const [toasts, setToasts] = useState<ReportReadyEvent[]>([])
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>())

  const dismiss = (id: string) => {
    clearTimeout(timers.current.get(id))
    timers.current.delete(id)
    setToasts((t) => t.filter((x) => x.reportId !== id))
  }

  useEffect(() => {
    const live = timers.current
    const off = onReportReady((e) => {
      setToasts((t) => [e, ...t.filter((x) => x.reportId !== e.reportId)].slice(0, 3))
      live.set(e.reportId, setTimeout(() => dismiss(e.reportId), LIFETIME_MS))
    })
    return () => {
      off()
      live.forEach(clearTimeout)
      live.clear()
    }
  }, [])

  return (
    <div className="pointer-events-none fixed inset-x-3 bottom-36 z-50 flex flex-col items-end gap-2 md:inset-x-auto md:bottom-20 md:right-4" aria-live="polite">
      {toasts.map((e) => (
        <div key={e.reportId} role="status" className="pointer-events-auto flex w-full max-w-sm items-center gap-3 glass-pop p-3 md:w-96">
          <p className="num flex-1 text-sm text-fg">
            {reportReadyText(e)} —{' '}
            <Link to={`/reports/${e.reportId}`} onClick={() => dismiss(e.reportId)} className="font-medium underline">Open</Link>
          </p>
          <button type="button" aria-label="Dismiss notification" onClick={() => dismiss(e.reportId)} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-ctl text-fg-2 hover:bg-hover">
            <X size={16} aria-hidden />
          </button>
        </div>
      ))}
    </div>
  )
}
