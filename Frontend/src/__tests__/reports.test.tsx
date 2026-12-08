import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { PdfViewer } from '../components/PdfViewer'
import { ReportToasts } from '../components/ReportToasts'
import { ReportDetailPage } from '../pages/ReportDetailPage'
import { ReportsPage } from '../pages/ReportsPage'
import { createReport } from '../services'
import { emitReportReady, reportReadyText } from '../utils/notify'

let created: string[] = []
let revoked: string[] = []

beforeEach(() => {
  created = []
  revoked = []
  let n = 0
  URL.createObjectURL = vi.fn(() => {
    const u = `blob:mock/${++n}`
    created.push(u)
    return u
  })
  URL.revokeObjectURL = vi.fn((u: string) => {
    revoked.push(u)
  })
})
afterEach(cleanup)

it('Reports page lists created versions with kind badge and link', async () => {
  const a = await createReport('INC-0042', 'en')
  await createReport('INC-0042', 'id')
  render(<MemoryRouter><ReportsPage /></MemoryRouter>)
  await waitFor(() => expect(screen.getAllByText(/INC-0042/).length).toBeGreaterThanOrEqual(2))
  expect(screen.getAllByText('Template').length).toBeGreaterThanOrEqual(2)
  expect((screen.getAllByRole('link')[0] as HTMLAnchorElement).getAttribute('href')).toContain('/reports/rpt-')
  expect(a.version).toBe(1)
})

it('viewer uses a Blob URL in an iframe and revokes it on unmount', async () => {
  const r = await createReport('INC-0043', 'en')
  const { unmount } = render(<PdfViewer reportId={r.reportId} title="t" />)
  const frame = await screen.findByTitle('t')
  expect(frame.tagName).toBe('IFRAME')
  expect(frame.getAttribute('src')).toBe('blob:mock/1')
  expect(created).toEqual(['blob:mock/1'])
  expect(revoked).toEqual([])
  unmount()
  expect(revoked).toEqual(['blob:mock/1'])
})

it('viewer revokes the previous Blob URL when the report changes', async () => {
  const a = await createReport('INC-0044', 'en')
  const b = await createReport('INC-0044', 'en')
  const { rerender } = render(<PdfViewer reportId={a.reportId} title="t" />)
  await screen.findByTitle('t')
  rerender(<PdfViewer reportId={b.reportId} title="t" />)
  await waitFor(() => expect(created.length).toBe(2))
  expect(revoked).toContain('blob:mock/1')
})

it('has Download and Open-in-new-tab controls', async () => {
  const r = await createReport('INC-0045', 'en')
  render(<PdfViewer reportId={r.reportId} title="t" />)
  await screen.findByTitle('t')
  const dl = screen.getByRole('link', { name: /Download/ }) as HTMLAnchorElement
  expect(dl.getAttribute('href')).toContain('/pdf?download=1')
  const open = screen.getByRole('link', { name: /Open in new tab/ }) as HTMLAnchorElement
  expect(open.getAttribute('href')).toBe('blob:mock/1')
  expect(open.target).toBe('_blank')
  expect(open.rel).toContain('noopener')
})

it('detail page shows metadata, copyable SHA-256, versions and "Generate new version"', async () => {
  const r = await createReport('INC-0046', 'en')
  await createReport('INC-0046', 'id')
  render(
    <MemoryRouter initialEntries={[`/reports/${r.reportId}`]}>
      <Routes><Route path="/reports/:reportId" element={<ReportDetailPage />} /></Routes>
    </MemoryRouter>,
  )
  expect(await screen.findByText('Versions (2)')).toBeTruthy()
  expect(screen.getByText('0'.repeat(64))).toBeTruthy()
  const writeText = vi.fn(() => Promise.resolve())
  Object.assign(navigator, { clipboard: { writeText } })
  fireEvent.click(screen.getByRole('button', { name: 'Copy SHA-256' }))
  expect(writeText).toHaveBeenCalledWith('0'.repeat(64))
  expect(screen.getByRole('button', { name: /Generate new version/ })).toBeTruthy()
  expect(await screen.findByTitle(/Report INC-0046 v1/)).toBeTruthy()
})

it('toast "Report INC-0002 v1 ready — Open" links to the report page', () => {
  render(<MemoryRouter><ReportToasts /></MemoryRouter>)
  act(() => emitReportReady({ reportId: 'rpt-abc', incidentId: 'INC-0002', version: 1, aiGenerated: true }))
  expect(reportReadyText({ incidentId: 'INC-0002', version: 1 })).toBe('Report INC-0002 v1 ready')
  expect(screen.getByRole('status').textContent).toContain('Report INC-0002 v1 ready — Open')
  expect((screen.getByRole('link', { name: 'Open' }) as HTMLAnchorElement).getAttribute('href')).toBe('/reports/rpt-abc')
})
