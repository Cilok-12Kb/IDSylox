import { Sparkles, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { Alert } from '../types'
import { ChatView } from './ChatView'
import { GlassModal } from './ui'

/** Side panel opened from alert detail. Context = this alert only. */
export function AssistantPanel({ alert, onClose }: { alert: Alert; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeRef.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <GlassModal variant="drawer" z="z-40" label="AI Assistant" closeLabel="Close assistant" onClose={onClose}>
        <header className="flex items-center justify-between gap-2 border-b border-line p-4">
          <div className="min-w-0">
            <p className="flex items-center gap-2 font-display font-semibold"><Sparkles size={16} className="text-fg" aria-hidden />AI Assistant</p>
            <p className="num truncate text-xs text-muted">Context: {alert.id} · {alert.attackClass} · {alert.srcIp}</p>
          </div>
          <button ref={closeRef} type="button" aria-label="Close" onClick={onClose} className="glass-ctl flex h-11 w-11 shrink-0 items-center justify-center"><X size={18} aria-hidden /></button>
        </header>
        <div className="min-h-0 flex-1">
          <ChatView alertId={alert.id} />
        </div>
    </GlassModal>
  )
}
