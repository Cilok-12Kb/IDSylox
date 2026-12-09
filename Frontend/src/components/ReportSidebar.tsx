import { Check, Copy, RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ReportKindBadge } from './ReportBadges'
import { formatBytes, formatWhen } from '../utils/format'
import { ConfirmPasswordDialog } from './ConfirmPasswordDialog'
import { Card, GlassButton, SeverityBadge } from './ui'
import { createReport, deleteReport } from '../services'
import type { Severity } from '../types'
import type { ReportDetail, ReportLanguage } from '../types/reports'
import { fallbackText } from '../utils/fallbackReasons'

const row = 'flex items-start justify-between gap-3 border-b border-line py-2 text-sm last:border-0'

export function CopyHash({ value }: { value: string }) {
  const [done, setDone] = useState(false)
  const copy = () => {
    void navigator.clipboard?.writeText(value).then(() => {
      setDone(true)
      setTimeout(() => setDone(false), 1500)
    })
  }
  return (
    <div className="space-y-1">
      <p className="num break-all text-xs text-fg-2">{value}</p>
      <button type="button" onClick={copy} aria-label="Copy SHA-256" className="glass-ctl flex min-h-9 items-center gap-1.5 px-3 text-xs">
        {done ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />}{done ? 'Copied' : 'Copy'}
      </button>
    </div>
  )
}

function Details({ d }: { d: ReportDetail }) {
  return (
    <Card title="Details">
      <dl>
        <div className={row}><dt className="text-fg-2">Incident</dt><dd className="num"><Link to={`/incidents/${d.incidentId}`} className="underline">{d.incidentId}</Link></dd></div>
        <div className={row}><dt className="text-fg-2">Alert</dt><dd className="num"><Link to={`/alerts/${d.alertId}`} className="underline">{d.alertId}</Link></dd></div>
        <div className={row}><dt className="text-fg-2">Class</dt><dd>{d.predictedClass}</dd></div>
        <div className={row}><dt className="text-fg-2">Severity</dt><dd><SeverityBadge severity={d.severity as Severity} /></dd></div>
        <div className={row}><dt className="text-fg-2">Kind</dt><dd><ReportKindBadge r={d} /></dd></div>
        {!d.aiGenerated && d.fallbackReason && <div className={row}><dt className="text-fg-2">Why template</dt><dd className="text-right text-xs">{fallbackText(d.fallbackReason)}</dd></div>}
        <div className={row}><dt className="text-fg-2">Model</dt><dd className="num text-xs">{[d.provider, d.model].filter(Boolean).join(' · ') || '—'}</dd></div>
        <div className={row}><dt className="text-fg-2">Language</dt><dd className="uppercase">{d.language}</dd></div>
        <div className={row}><dt className="text-fg-2">Created</dt><dd className="num text-xs">{formatWhen(d.createdAt)}</dd></div>
        <div className={row}><dt className="text-fg-2">By</dt><dd>{d.createdBy ?? '—'}</dd></div>
        <div className={row}><dt className="text-fg-2">Size</dt><dd className="num">{formatBytes(d.sizeBytes)}</dd></div>
      </dl>
      <div className="mt-3 space-y-1"><p className="text-xs text-muted">SHA-256 of the PDF file</p><CopyHash value={d.sha256} /></div>
    </Card>
  )
}

function Versions({ d }: { d: ReportDetail }) {
  return (
    <Card title={`Versions (${d.versions.length})`}>
      <ul className="space-y-1">
        {d.versions.map((v) => (
          <li key={v.reportId}>
            <Link to={`/reports/${v.reportId}`} aria-current={v.reportId === d.reportId ? 'page' : undefined} className={`flex min-h-11 items-center justify-between rounded-ctl px-3 text-sm ${v.reportId === d.reportId ? 'bg-active text-fg' : 'text-fg-2 hover:bg-hover'}`}>
              <span className="num">v{v.version}</span>
              <span className="num text-xs">{formatWhen(v.createdAt)}</span>
              <span className="text-xs">{v.aiGenerated ? 'AI' : 'Template'}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Regenerate({ d }: { d: ReportDetail }) {
  const nav = useNavigate()
  const [lang, setLang] = useState<ReportLanguage>(d.language)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const run = async () => {
    setBusy(true)
    setErr(null)
    try {
      const next = await createReport(d.incidentId, lang)
      nav(`/reports/${next.reportId}`)
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed to generate a new version')
    } finally {
      setBusy(false)
    }
  }
  return (
    <Card title="Generate new version">
      <div className="space-y-2">
        <select aria-label="Report language" className="min-h-11 w-full glass-ctl px-3 text-fg" value={lang} onChange={(e) => setLang(e.target.value as ReportLanguage)}>
          <option value="en">English</option>
          <option value="id">Bahasa Indonesia</option>
        </select>
        <button type="button" disabled={busy} onClick={() => void run()} className="btn-primary flex min-h-11 w-full items-center justify-center gap-2 rounded-ctl px-4 font-medium disabled:opacity-60">
          <RefreshCw size={16} aria-hidden />{busy ? 'Generating…' : 'Generate new version'}
        </button>
        {err && <p role="alert" className="text-xs text-flagged-fg">{err}</p>}
        <p className="text-xs text-muted">Existing versions are never changed; a new PDF is added.</p>
      </div>
    </Card>
  )
}

function DeleteReport({ d }: { d: ReportDetail }) {
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  return (
    <Card title="Delete report">
      <p className="mb-2 text-xs text-muted">Removes only this version ({`v${d.version}`}). Your password is required.</p>
      <GlassButton variant="danger" className="w-full" onClick={() => setOpen(true)}><Trash2 size={16} aria-hidden />Delete this version</GlassButton>
      {open && (
        <ConfirmPasswordDialog
          title={`Delete ${d.incidentId} v${d.version}`}
          description="This permanently deletes this report version. Other versions are kept."
          confirmLabel="Delete"
          danger
          onConfirm={async (password) => {
            await deleteReport(d.reportId, password)
            nav('/reports')
          }}
          onClose={() => setOpen(false)}
        />
      )}
    </Card>
  )
}

export function ReportSidebar({ d }: { d: ReportDetail }) {
  return (
    <aside className="space-y-4">
      <Details d={d} />
      <Versions d={d} />
      <Regenerate d={d} />
      <DeleteReport d={d} />
    </aside>
  )
}
