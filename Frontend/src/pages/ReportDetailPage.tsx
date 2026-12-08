import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { PdfViewer } from '../components/PdfViewer'
import { ReportSidebar } from '../components/ReportSidebar'
import { ErrorState, PageHeader, Skeleton } from '../components/ui'
import { getReport } from '../services'
import type { ReportDetail } from '../types/reports'

export function ReportDetailPage() {
  const { reportId = '' } = useParams()
  const [res, setRes] = useState<{ id: string; data: ReportDetail } | null>(null)
  const [err, setErr] = useState<{ id: string; message: string } | null>(null)

  const load = useCallback(() => {
    getReport(reportId).then((data) => setRes({ id: reportId, data }), (e: Error) => setErr({ id: reportId, message: e.message }))
  }, [reportId])
  useEffect(load, [load])

  const data = res?.id === reportId ? res.data : null
  const failed = err?.id === reportId ? err : null

  if (failed) {
    return (
      <div className="space-y-4">
        <Link to="/reports" className="inline-flex min-h-11 items-center text-fg hover:underline">← Back to reports</Link>
        <ErrorState message={failed.message} onRetry={() => { setErr(null); load() }} />
      </div>
    )
  }
  if (!data) return <div className="space-y-4" aria-busy="true"><Skeleton className="h-20" /><Skeleton className="h-96" /></div>

  return (
    <div className="space-y-4">
      <PageHeader crumbs={[{ label: 'Reports', to: '/reports' }, { label: `${data.incidentId} v${data.version}` }]} title="Report" subtitle={`${data.incidentId} · version ${data.version}`} />
      <div className="grid gap-4 lg:grid-cols-[22rem_1fr]">
        <ReportSidebar d={data} />
        <section aria-label="PDF viewer" className="min-w-0 rounded-card bg-surface p-3">
          <PdfViewer reportId={data.reportId} title={`Report ${data.incidentId} v${data.version}`} />
        </section>
      </div>
    </div>
  )
}
