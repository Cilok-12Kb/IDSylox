import type { Severity } from './index'

/** Metadata of one PDF report version. The PDF itself is fetched separately (never embedded in JSON). */
export interface ReportMetaItem {
  reportId: string
  incidentId: string
  alertId: string
  version: number
  createdAt: string
  createdBy: string | null
  provider: string | null
  model: string | null
  aiGenerated: boolean
  fallbackReason: string | null
  severity: Severity
  predictedClass: string
  sha256: string
  sizeBytes: number
  language: 'en' | 'id'
}

export interface ReportVersion {
  reportId: string
  version: number
  createdAt: string
  aiGenerated: boolean
}

export interface ReportDetail extends ReportMetaItem {
  versions: ReportVersion[]
}

export interface ReportQuery {
  search?: string
  severity?: string
  class?: string
  aiGenerated?: boolean
  incidentId?: string
  page?: number
  pageSize?: number
}

export type ReportLanguage = 'en' | 'id'
