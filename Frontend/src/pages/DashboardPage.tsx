import { Activity, Bell, ChartArea, ChartPie, Crosshair, LayoutDashboard, PlugZap } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { ClassDonut, TrafficChart } from '../components/charts'
import { KpiCard, KpiCardSkeleton } from '../components/KpiCard'
import { LiveBubbles, type LiveBubbleEvent } from '../components/LiveBubbles'
import { RecentAlerts } from '../components/RecentAlerts'
import { ThreatLevel } from '../components/ThreatLevel'
import { TopAttackers, TopPorts } from '../components/TopPanels'
import { Card, ErrorState, PageHeader, Skeleton } from '../components/ui'
import { getDashboard, subscribeLive } from '../services'
import type { DashboardData } from '../types'

function DashboardSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading dashboard">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }, (_, i) => <KpiCardSkeleton key={i} />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-80 lg:col-span-2" />
        <Skeleton className="h-80" />
      </div>
      <Skeleton className="h-96" />
    </div>
  )
}

export function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [freshId, setFreshId] = useState<string | null>(null)
  const [liveEvent, setLiveEvent] = useState<LiveBubbleEvent | null>(null)

  const fetchData = useCallback(() => {
    getDashboard().then(setData, (e: Error) => setError(e.message))
  }, [])

  const retry = () => {
    setError(null)
    setData(null)
    fetchData()
  }

  useEffect(fetchData, [fetchData])

  // Live simulation lives in the service; the page only subscribes.
  useEffect(() => {
    if (!data) return
    return subscribeLive((u) => {
      setData(u.data)
      setFreshId(u.alert?.id ?? null)
      setLiveEvent({ id: u.flow.id, attackClass: u.flow.predictedClass, severity: u.alert?.severity ?? null })
    })
    // subscribe once data is first available
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data === null])

  if (error) return <ErrorState message={error} onRetry={retry} />
  if (!data) return <DashboardSkeleton />

  return (
    <div className="space-y-5">
      <PageHeader
        icon={LayoutDashboard}
        title="Dashboard"
        subtitle="Network activity over the last 24 hours"
        actions={
          <span className="glass-ctl flex items-center gap-2 px-3 py-1.5 text-xs text-ok-fg" role="status">
            <Activity size={14} className="live-pulse" aria-hidden />
            Live
          </span>
        }
      />

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-5">
        {data.kpis.map((k) => <KpiCard key={k.key} kpi={k} />)}
      </div>

      <ThreatLevel data={data} />

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Traffic per minute" icon={ChartArea} className="lg:col-span-2">
          <div className="mb-2 flex gap-4 text-xs text-muted">
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-benign" aria-hidden />Benign</span>
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-sev-critical-fg" aria-hidden />Malicious</span>
          </div>
          <LiveBubbles event={liveEvent} />
          <TrafficChart data={data.traffic} />
        </Card>
        <Card title="Attack class distribution" icon={ChartPie}>
          <ClassDonut data={data.classDistribution} />
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Recent alerts" icon={Bell} className="lg:col-span-2">
          <RecentAlerts alerts={data.recentAlerts} highlightId={freshId} />
        </Card>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-1">
          <Card title="Top attacker IPs" icon={Crosshair}><TopAttackers items={data.topAttackers} /></Card>
          <Card title="Top target ports" icon={PlugZap}><TopPorts items={data.topPorts} /></Card>
        </div>
      </div>
    </div>
  )
}
