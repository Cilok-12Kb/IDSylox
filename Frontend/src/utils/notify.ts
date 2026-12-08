/** Tiny app-wide notification bus (no library): the chat publishes, <ReportToasts/> in MainLayout shows. */
export interface ReportReadyEvent {
  reportId: string
  incidentId: string
  version: number
  aiGenerated: boolean
}

type Listener = (e: ReportReadyEvent) => void
const listeners = new Set<Listener>()

export function onReportReady(fn: Listener): () => void {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export function emitReportReady(e: ReportReadyEvent): void {
  listeners.forEach((fn) => fn(e))
}

export const reportReadyText = (e: Pick<ReportReadyEvent, 'incidentId' | 'version'>): string =>
  `Report ${e.incidentId} v${e.version} ready`
