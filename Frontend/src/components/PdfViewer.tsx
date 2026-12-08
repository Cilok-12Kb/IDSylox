import { Download, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { fetchReportPdf, reportPdfUrl } from '../services'
import { Skeleton } from './ui'

type State = { reportId: string; url: string | null; error: string | null }

/**
 * PDF viewer: fetches the PDF with the session cookie, shows it from a Blob URL in an <iframe>, and REVOKES the URL
 * when the report changes or the page is left. Falls back to a Download button when the browser cannot show PDFs.
 * The viewer area has a solid background (readability), not glass.
 */
export function PdfViewer({ reportId, title }: { reportId: string; title: string }) {
  const [state, setState] = useState<State | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    let created: string | null = null
    fetchReportPdf(reportId, ctrl.signal).then(
      (blob) => {
        created = URL.createObjectURL(blob)
        setState({ reportId, url: created, error: null })
      },
      (e: unknown) => {
        if (!ctrl.signal.aborted) setState({ reportId, url: null, error: e instanceof Error ? e.message : 'Failed to load the PDF' })
      },
    )
    return () => {
      ctrl.abort()
      if (created) URL.revokeObjectURL(created)
    }
  }, [reportId])

  const current = state?.reportId === reportId ? state : null
  const canInline = typeof navigator === 'undefined' || (navigator as Navigator & { pdfViewerEnabled?: boolean }).pdfViewerEnabled !== false

  if (!current) return <Skeleton className="h-[70vh]" />
  if (current.error || !current.url) {
    return <p role="alert" className="rounded-card bg-flagged-bg p-4 text-flagged-fg">Could not load the PDF: {current.error}</p>
  }
  return (
    <div className="space-y-2">
      <div className="no-print flex flex-wrap gap-2">
        <a href={reportPdfUrl(reportId, true)} className="btn-primary flex min-h-11 items-center gap-2 rounded-ctl px-4 font-medium">
          <Download size={16} aria-hidden />Download
        </a>
        <a href={current.url} target="_blank" rel="noreferrer noopener" className="glass-ctl flex min-h-11 items-center gap-2 px-4">
          <ExternalLink size={16} aria-hidden />Open in new tab
        </a>
      </div>
      {canInline ? (
        <iframe title={title} src={current.url} className="h-[75vh] w-full rounded-card border border-line bg-white" />
      ) : (
        <p className="rounded-card border border-line bg-surface p-4 text-fg-2">
          This browser cannot display PDFs inline. Use the Download button above.
        </p>
      )}
    </div>
  )
}
