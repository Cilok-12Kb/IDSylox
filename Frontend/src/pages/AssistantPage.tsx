import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChatView } from '../components/ChatView'
import { getAlerts } from '../services'
import type { Alert } from '../types'

export function AssistantPage() {
  const [params, setParams] = useSearchParams()
  const [options, setOptions] = useState<Alert[]>([])
  const alertId = params.get('alert') ?? undefined

  useEffect(() => {
    let cancelled = false
    getAlerts({ pageSize: 60, sortBy: 'timestamp', sortDir: 'desc' }).then((p) => {
      if (!cancelled) setOptions(p.items)
    })
    return () => {
      cancelled = true
    }
  }, [])

  const current = options.find((a) => a.id === alertId)

  return (
    <div className="flex h-[calc(100dvh-8.5rem)] flex-col gap-4 lg:h-[calc(100dvh-7rem)]">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-semibold">AI Assistant</h1>
          <p className="text-muted">Incident-response help: explain alerts, propose mitigations, draft reports.</p>
        </div>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Alert context
          <select
            value={alertId ?? ''}
            onChange={(e) => setParams(e.target.value ? { alert: e.target.value } : {})}
            className="num min-h-11 max-w-full rounded-ctl border border-line bg-panel px-3 text-sm text-fg"
          >
            <option value="">None</option>
            {options.map((a) => (
              <option key={a.id} value={a.id}>{a.id} · {a.attackClass} · {a.srcIp}</option>
            ))}
          </select>
        </label>
      </div>
      <section className="card min-h-0 flex-1 overflow-hidden">
        {/* key resets the conversation when the alert context changes */}
        <ChatView key={current?.id ?? 'none'} alertId={current?.id} />
      </section>
    </div>
  )
}
