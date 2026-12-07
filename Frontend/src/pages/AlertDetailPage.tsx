import { ChartBar, FlaskConical, History, Image as ImageIcon, ListOrdered, Sparkles, Table2 } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AssistantPanel } from '../components/AssistantPanel'
import { ImportanceChart, ProbabilityChart } from '../components/detailCharts'
import { BackLink, FeatureTable, SourceTimeline } from '../components/DetailParts'
import { FlowImageViewer } from '../components/FlowImageViewer'
import { GroundTruthLine, HashMismatchWarning, HeuristicContributions, PipelineWarnings } from '../components/ReplayParts'
import { AlertStatusSelect } from '../components/Badges'
import { Card, ClassDot, ErrorState, LiquidFill, PageHeader, SeverityBadge, Skeleton } from '../components/ui'
import { getAlertDetail, updateAlertStatus } from '../services'
import type { AlertDetail, AlertStatus } from '../types'

function DetailSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading alert">
      <Skeleton className="h-24" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Skeleton className="h-96" />
        <Skeleton className="h-96" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
    </div>
  )
}

export function AlertDetailPage() {
  const { id = '' } = useParams()
  const [res, setRes] = useState<{ id: string; detail: AlertDetail } | null>(null)
  const [err, setErr] = useState<{ id: string; message: string } | null>(null)
  const [tick, setTick] = useState(0)
  const [saving, setSaving] = useState(false)
  const [aiOpen, setAiOpen] = useState(false)
  const [selectedFeature, setSelectedFeature] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getAlertDetail(id).then(
      (detail) => {
        if (!cancelled) setRes({ id, detail })
      },
      (e: Error) => {
        if (!cancelled) setErr({ id, message: e.message })
      },
    )
    return () => {
      cancelled = true
    }
  }, [id, tick])

  const closeAi = useCallback(() => setAiOpen(false), [])

  const changeStatus = async (status: AlertStatus) => {
    setSaving(true)
    try {
      const updated = await updateAlertStatus(id, status)
      setRes((r) => (r ? { ...r, detail: { ...r.detail, alert: updated } } : r))
    } finally {
      setSaving(false)
    }
  }

  const failed = err?.id === id ? err : null
  const d = res?.id === id ? res.detail : null
  if (failed) {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={failed.message} onRetry={() => { setErr(null); setTick((t) => t + 1) }} />
      </div>
    )
  }
  if (!d) return <DetailSkeleton />

  const { alert, flow } = d
  return (
    <div className="space-y-5">
      <PageHeader
        crumbs={[{ label: 'Alerts', to: '/alerts' }, { label: alert.id }]}
        title="Alert detail"
        subtitle={`${alert.srcIp}:${alert.srcPort} → ${alert.dstIp}:${alert.dstPort} · ${alert.protocol}`}
      />

      <header className="glass-1 flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-display text-2xl font-semibold"><ClassDot attackClass={alert.attackClass} /></h2>
            <SeverityBadge severity={alert.severity} />
          </div>
          <p className="num flex flex-wrap gap-x-4 gap-y-1 text-fg-2">
            <span>{alert.id}</span>
            <span>Confidence {(alert.confidence * 100).toFixed(1)}%</span>
            <span>{new Date(alert.timestamp).toISOString().replace('T', ' ').slice(0, 19)} UTC</span>
          </p>
          <GroundTruthLine detail={d} />
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <LiquidFill value={alert.confidence * 100} label="Prediction confidence" size={72}>
            <span className="num text-sm font-semibold">{(alert.confidence * 100).toFixed(0)}%</span>
          </LiquidFill>
          <AlertStatusSelect value={alert.status} onChange={changeStatus} disabled={saving} />
          {/* AI element: rotating gradient border + sparkle icon. */}
          <button type="button" onClick={() => setAiOpen(true)} className="ai-border flex min-h-11 items-center gap-2 rounded-ctl px-4 font-medium text-fg">
            <Sparkles size={16} className="text-fg" aria-hidden />Analyze with AI
          </button>
        </div>
      </header>

      <PipelineWarnings warnings={d.warnings} />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Adaptive-Resolution Flow-as-Image" icon={ImageIcon}>
          {d.featureOrderMismatch ? <HashMismatchWarning /> : <FlowImageViewer detail={d} selectedFeature={selectedFeature} />}
        </Card>
        <Card title="NetFlow features" icon={Table2}><FeatureTable features={d.features} /></Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Class probabilities" icon={ChartBar}><ProbabilityChart prediction={d.prediction} classNames={d.classNames} /></Card>
        <Card title="Feature importance (top 10)" icon={ListOrdered}><ImportanceChart selected={selectedFeature} onSelect={setSelectedFeature} /></Card>
      </div>

      {d.explanation && (
        <Card title="Feature highlights (heuristic)" icon={FlaskConical}><HeuristicContributions detail={d} /></Card>
      )}

      <Card title={`Other flows from ${flow.srcIp}`} icon={History}>
        <SourceTimeline srcIp={flow.srcIp} flows={d.related} currentId={flow.id} />
      </Card>

      {aiOpen && <AssistantPanel alert={alert} onClose={closeAi} />}
    </div>
  )
}
