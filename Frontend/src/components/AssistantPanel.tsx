import { Sparkles, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import type { Alert } from '../types'
import { ChatView } from './ChatView'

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
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label="AI Assistant">
      <button type="button" aria-label="Close assistant" className="absolute inset-0 bg-bg/70" onClick={onClose} tabIndex={-1} />
      <aside className="relative flex h-full w-full max-w-lg flex-col border-l border-line bg-panel">
        <header className="flex items-center justify-between gap-2 border-b border-line p-4">
          <div className="min-w-0">
            <p className="flex items-center gap-2 font-display font-semibold"><Sparkles size={16} className="text-accent" aria-hidden />AI Assistant</p>
            <p className="num truncate text-xs text-muted">Context: {alert.id} · {alert.attackClass} · {alert.srcIp}</p>
          </div>
          <button ref={closeRef} type="button" aria-label="Close" onClick={onClose} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-ctl border border-line"><X size={18} aria-hidden /></button>
        </header>
        <div className="min-h-0 flex-1">
          <ChatView alertId={alert.id} />
        </div>
      </aside>
    </div>
  )
}
