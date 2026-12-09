import type { Page } from '../types'
import type { ReportDetail, ReportLanguage, ReportMetaItem, ReportQuery } from '../types/reports'
import { simulate } from './api'
import { API_URL, ApiError, USE_MOCK, confirmHeader, handleUnauthorized, request } from './http'

/** Mock mode keeps the UI usable without a backend; the PDF bytes below are a tiny valid one-page document. */
const MOCK_REPORTS: ReportMetaItem[] = []
const MOCK_PDF = '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 80]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF'

/** POST /incidents/{id}/reports — creates a NEW version (AI report, or template when AI is unavailable). */
export const createReport = (incidentId: string, language: ReportLanguage): Promise<ReportMetaItem> =>
  USE_MOCK
    ? simulate(() => {
        const version = 1 + MOCK_REPORTS.filter((r) => r.incidentId === incidentId).length
        const item: ReportMetaItem = {
          reportId: `rpt-${String(MOCK_REPORTS.length + 1).padStart(12, '0')}`, incidentId, alertId: 'alert-0001', version,
          createdAt: new Date().toISOString(), createdBy: 'mock', provider: null, model: null, aiGenerated: false,
          fallbackReason: 'disabled', severity: 'high', predictedClass: 'Exploits', sha256: '0'.repeat(64),
          sizeBytes: MOCK_PDF.length, language,
        }
        MOCK_REPORTS.unshift(item)
        return item
      })
    : request<ReportMetaItem>(`/incidents/${encodeURIComponent(incidentId)}/reports`, { method: 'POST', body: { language } })

/** GET /reports — filters: search, severity, class, aiGenerated, incidentId, page. */
export const getReports = (q: ReportQuery = {}): Promise<Page<ReportMetaItem>> =>
  USE_MOCK
    ? simulate(() => {
        const items = MOCK_REPORTS.filter((r) => (!q.incidentId || r.incidentId === q.incidentId)
          && (q.aiGenerated === undefined || r.aiGenerated === q.aiGenerated)
          && (!q.search || `${r.reportId} ${r.incidentId}`.toLowerCase().includes(q.search.toLowerCase())))
        return { items, total: items.length, page: q.page ?? 1, pageSize: q.pageSize ?? 20 }
      })
    : request<Page<ReportMetaItem>>('/reports', { query: q })

/** GET /reports/{id} — metadata + other versions of the same incident. */
export const getReport = (reportId: string): Promise<ReportDetail> =>
  USE_MOCK
    ? simulate(() => {
        const r = MOCK_REPORTS.find((x) => x.reportId === reportId)
        if (!r) throw new ApiError(404, 'Report not found')
        const versions = MOCK_REPORTS.filter((x) => x.incidentId === r.incidentId)
          .map((x) => ({ reportId: x.reportId, version: x.version, createdAt: x.createdAt, aiGenerated: x.aiGenerated }))
        return { ...r, versions }
      })
    : request<ReportDetail>(`/reports/${encodeURIComponent(reportId)}`)

export const reportPdfUrl = (reportId: string, download = false): string =>
  `${API_URL}/reports/${encodeURIComponent(reportId)}/pdf${download ? '?download=1' : ''}`

/** Fetch the PDF with the session cookie and return a Blob (the caller creates and REVOKES the object URL). */
export async function fetchReportPdf(reportId: string, signal?: AbortSignal): Promise<Blob> {
  if (USE_MOCK) return new Blob([MOCK_PDF], { type: 'application/pdf' })
  const res = await fetch(reportPdfUrl(reportId), { credentials: 'include', signal })
  if (res.status === 401) handleUnauthorized()
  if (!res.ok) throw new ApiError(res.status, res.statusText || `HTTP ${res.status}`)
  return res.blob()
}

/** DELETE /reports/{id} — needs the current password (X-Confirm-Password). */
export const deleteReport = (reportId: string, password: string): Promise<void> =>
  USE_MOCK ? simulate(() => undefined) : request<void>(`/reports/${encodeURIComponent(reportId)}`, { method: 'DELETE', headers: confirmHeader(password) })
