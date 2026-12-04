import { Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChatView } from '../components/ChatView'
import { PageHeader } from '../components/ui'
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
      <PageHeader
        icon={Sparkles}
        title="AI Assistant"
        subtitle="Incident-response help: explain alerts, propose mitigations, draft reports."
        actions={
          <label className="flex flex-col gap-1 text-xs text-muted">
            Alert context
            <select
              value={alertId ?? ''}
              onChange={(e) => setParams(e.target.value ? { alert: e.target.value } : {})}
              className="num min-h-11 max-w-full glass-ctl px-3 text-sm text-fg"
            >
              <option value="">None</option>
              {options.map((a) => (
                <option key={a.id} value={a.id}>{a.id} · {a.attackClass} · {a.srcIp}</option>
              ))}
            </select>
          </label>
        }
      />
      {/* AI identity: rotating gradient border (only AI elements use .ai-border). */}
      <section className="glass-1 ai-border min-h-0 flex-1 overflow-hidden">
        {/* key resets the conversation when the alert context changes */}
        <ChatView key={current?.id ?? 'none'} alertId={current?.id} />
      </section>
    </div>
  )
}
