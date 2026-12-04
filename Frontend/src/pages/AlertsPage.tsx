import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AlertFilters } from '../components/AlertFilters'
import { AlertsTable } from '../components/AlertsTable'
import { EmptyState, ErrorState, Skeleton } from '../components/ui'
import { getAlerts } from '../services'
import type { Alert, AlertQuery, AlertSortKey, Page } from '../types'

const PAGE_SIZE = 10
const pgBtn = 'flex h-11 w-11 items-center justify-center rounded-ctl border border-line disabled:opacity-40'

export function AlertsPage() {
  // ?ip= comes from the command palette and the Hosts page.
  const initialIp = useSearchParams()[0].get('ip') ?? ''
  const [q, setQ] = useState<AlertQuery>({ page: 1, pageSize: PAGE_SIZE, sortBy: 'timestamp', sortDir: 'desc', ip: initialIp || undefined })
  const [search, setSearch] = useState('')
  const [ip, setIp] = useState(initialIp)
  const [res, setRes] = useState<{ query: AlertQuery; page: Page<Alert> } | null>(null)
  const [err, setErr] = useState<{ query: AlertQuery; message: string } | null>(null)
  const [tick, setTick] = useState(0)

  // Debounce the text inputs into the query.
  useEffect(() => {
    const t = setTimeout(() => {
      const s = search || undefined
      const i = ip || undefined
      setQ((p) => (p.search === s && p.ip === i ? p : { ...p, search: s, ip: i, page: 1 }))
    }, 300)
    return () => clearTimeout(t)
  }, [search, ip])

  // Results are tagged with the query that produced them, so "loading" is derived (no sync setState in effect).
  useEffect(() => {
    let cancelled = false
    getAlerts(q).then(
      (page) => {
        if (!cancelled) setRes({ query: q, page })
      },
      (e: Error) => {
        if (!cancelled) setErr({ query: q, message: e.message })
      },
    )
    return () => {
      cancelled = true
    }
  }, [q, tick])

  const page = res?.query === q ? res.page : null
  const failed = err?.query === q ? err : null
  const last = res?.page
  const totalPages = last ? Math.max(1, Math.ceil(last.total / PAGE_SIZE)) : 1

  const patch = (p: Partial<AlertQuery>) => setQ((prev) => ({ ...prev, ...p, page: 1 }))
  const onSort = (k: AlertSortKey) =>
    setQ((p) => ({
      ...p,
      sortBy: k,
      sortDir: (p.sortBy ?? 'timestamp') === k && p.sortDir === 'desc' ? 'asc' : 'desc',
      page: 1,
    }))
  const go = (d: number) => setQ((p) => ({ ...p, page: (p.page ?? 1) + d }))

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Alerts</h1>
        <p className="text-muted">Detections from the CNN classifier. Open one for flow image and explainability.</p>
      </div>
      <AlertFilters q={q} search={search} ip={ip} onSearch={setSearch} onIp={setIp} onPatch={patch} />

      {failed ? (
        <ErrorState message={failed.message} onRetry={() => { setErr(null); setTick((t) => t + 1) }} />
      ) : !page ? (
        <div className="space-y-2" aria-busy="true" aria-label="Loading alerts">
          {Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-12" />)}
        </div>
      ) : page.items.length === 0 ? (
        <EmptyState title="No alerts match these filters" hint="Adjust or clear the filters to see more results." />
      ) : (
        <>
          <AlertsTable items={page.items} q={q} onSort={onSort} />
          <nav className="flex items-center justify-between gap-2" aria-label="Pagination">
            <p className="text-muted"><span className="num">{page.total}</span> alerts</p>
            <div className="flex items-center gap-2">
              <button type="button" aria-label="Previous page" disabled={page.page <= 1} onClick={() => go(-1)} className={pgBtn}><ChevronLeft size={18} aria-hidden /></button>
              <span className="num px-2">{page.page} / {totalPages}</span>
              <button type="button" aria-label="Next page" disabled={page.page >= totalPages} onClick={() => go(1)} className={pgBtn}><ChevronRight size={18} aria-hidden /></button>
            </div>
          </nav>
        </>
      )}
    </div>
  )
}
