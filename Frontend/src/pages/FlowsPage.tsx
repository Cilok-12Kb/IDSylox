import { ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ClassDot, EmptyState, ErrorState, Skeleton } from '../components/ui'
import { getFlows } from '../services'
import { ATTACK_CLASSES, type AttackClass, type Flow, type FlowQuery, type Page } from '../types'

const PAGE_SIZE = 15
const ctl = 'min-h-11 rounded-ctl border border-line bg-panel px-3 text-fg placeholder:text-muted'
const bytes = (n: number) => (n >= 1024 ? `${(n / 1024).toFixed(1)} KB` : `${n} B`)

export function FlowsPage() {
  const [q, setQ] = useState<FlowQuery>({ page: 1, pageSize: PAGE_SIZE })
  const [search, setSearch] = useState('')
  const [res, setRes] = useState<{ query: FlowQuery; page: Page<Flow> } | null>(null)
  const [err, setErr] = useState<{ query: FlowQuery; message: string } | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const t = setTimeout(() => {
      const s = search || undefined
      setQ((p) => (p.search === s ? p : { ...p, search: s, page: 1 }))
    }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    getFlows(q).then(
      (page) => { if (!cancelled) setRes({ query: q, page }) },
      (e: Error) => { if (!cancelled) setErr({ query: q, message: e.message }) },
    )
    return () => { cancelled = true }
  }, [q, tick])

  const page = res?.query === q ? res.page : null
  const failed = err?.query === q ? err : null
  const totalPages = res ? Math.max(1, Math.ceil(res.page.total / PAGE_SIZE)) : 1
  const go = (d: number) => setQ((p) => ({ ...p, page: (p.page ?? 1) + d }))
  const pgBtn = 'flex h-11 w-11 items-center justify-center rounded-ctl border border-line disabled:opacity-40'

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-semibold">Flows</h1>
        <p className="text-muted">Network flows and the model's prediction for each.</p>
      </div>

      <div className="card grid gap-3 p-4 sm:grid-cols-3">
        <label className="relative sm:col-span-2">
          <span className="sr-only">Search flows</span>
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <input className={`${ctl} w-full pl-9`} placeholder="Search IP, port, flow id…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <select aria-label="Predicted class" className={ctl} value={q.predictedClass ?? ''} onChange={(e) => setQ({ ...q, predictedClass: (e.target.value || undefined) as AttackClass | undefined, page: 1 })}>
          <option value="">All classes</option>
          {ATTACK_CLASSES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </div>

      {failed ? (
        <ErrorState message={failed.message} onRetry={() => { setErr(null); setTick((t) => t + 1) }} />
      ) : !page ? (
        <div className="space-y-2" aria-busy="true" aria-label="Loading flows">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>
      ) : page.items.length === 0 ? (
        <EmptyState title="No flows match these filters" hint="Try a different class or clear the search." />
      ) : (
        <>
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[860px] text-left">
              <thead className="text-xs uppercase text-muted">
                <tr className="border-b border-line">
                  {['Time (UTC)', 'Source → Destination', 'Proto', 'L7', 'In / Out', 'Duration', 'Prediction', 'Conf.'].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {page.items.map((f) => (
                  <tr key={f.id} className="border-b border-line last:border-0 hover:bg-panel">
                    <td className="num px-4 py-2.5 text-fg-2">{f.timestamp.slice(11, 19)}</td>
                    <td className="num px-4 py-2.5 text-fg-2">{f.srcIp}:{f.srcPort} → {f.dstIp}:{f.dstPort}</td>
                    <td className="num px-4 py-2.5">{f.protocol}</td>
                    <td className="px-4 py-2.5">{f.l7Proto}</td>
                    <td className="num px-4 py-2.5 text-fg-2">{bytes(f.inBytes)} / {bytes(f.outBytes)}</td>
                    <td className="num px-4 py-2.5 text-fg-2">{f.durationMs} ms</td>
                    <td className="px-4 py-2.5"><ClassDot attackClass={f.predictedClass} /></td>
                    <td className="num px-4 py-2.5">{(f.confidence * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="flex items-center justify-between gap-2" aria-label="Pagination">
            <p className="text-muted"><span className="num">{page.total}</span> flows</p>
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
