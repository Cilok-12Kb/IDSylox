import { CornerDownLeft, Search } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NAV_ITEMS } from '../layouts/nav'
import { searchAll, type SearchResults } from '../services'
import { ClassDot, SeverityBadge } from './ui'

interface Item {
  key: string
  group: string
  label: string
  hint?: string
  to: string
  render?: () => React.ReactNode
}

const EMPTY: SearchResults = { alerts: [], incidents: [], ips: [] }

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const nav = useNavigate()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<{ q: string; data: SearchResults }>({ q: '', data: EMPTY })
  const [active, setActive] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLUListElement>(null)

  // Debounced async search; results are tagged with their query so stale ones are ignored.
  useEffect(() => {
    const q = query.trim()
    if (!open || !q) return
    let cancelled = false
    const t = setTimeout(() => {
      searchAll(q).then((data) => {
        if (!cancelled) setResults({ q, data })
      })
    }, 150)
    return () => {
      cancelled = true
      clearTimeout(t)
    }
  }, [query, open])

  const items = useMemo<Item[]>(() => {
    const q = query.trim().toLowerCase()
    const pages: Item[] = NAV_ITEMS
      .filter((n) => !q || n.label.toLowerCase().includes(q))
      .map((n) => ({ key: `p-${n.to}`, group: 'Pages', label: n.label, to: n.to }))
    const data = results.q === query.trim() ? results.data : EMPTY
    return [
      ...pages,
      ...data.alerts.map((a): Item => ({
        key: a.id, group: 'Alerts', label: a.id, to: `/alerts/${a.id}`,
        render: () => (
          <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
            <span className="num">{a.id}</span><ClassDot attackClass={a.attackClass} /><SeverityBadge severity={a.severity} />
            <span className="num truncate text-xs text-muted">{a.srcIp} → {a.dstIp}:{a.dstPort}</span>
          </span>
        ),
      })),
      ...data.incidents.map((i): Item => ({ key: i.id, group: 'Incidents', label: i.id, hint: i.title, to: `/incidents/${i.id}` })),
      ...data.ips.map((h): Item => ({
        key: `ip-${h.ip}`, group: 'IP addresses', label: h.ip,
        hint: `${h.label ? `${h.label} · ` : ''}${h.alerts} alerts`, to: `/alerts?ip=${encodeURIComponent(h.ip)}`,
      })),
    ]
  }, [query, results])

  const go = useCallback((it: Item) => { onClose(); nav(it.to) }, [nav, onClose])

  useEffect(() => {
    if (open) inputRef.current?.focus()
  }, [open])

  useEffect(() => {
    listRef.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })
  }, [active])

  if (!open) return null

  const safeActive = Math.min(active, Math.max(0, items.length - 1))
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(Math.min(safeActive + 1, items.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(safeActive - 1, 0)) }
    else if (e.key === 'Enter' && items[safeActive]) { e.preventDefault(); go(items[safeActive]) }
    else if (e.key === 'Escape') onClose()
  }
  const searching = query.trim() !== '' && results.q !== query.trim()

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center p-4 pt-[12vh]" role="dialog" aria-modal="true" aria-label="Command palette">
      <button type="button" tabIndex={-1} aria-label="Close" className="absolute inset-0 bg-bg/80" onClick={onClose} />
      <div className="card relative w-full max-w-xl overflow-hidden bg-panel" onKeyDown={onKey}>
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search size={18} className="text-muted" aria-hidden />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => { setQuery(e.target.value); setActive(0) }}
            placeholder="Go to page, or search alert, incident, IP…"
            aria-label="Search"
            role="combobox"
            aria-expanded
            aria-controls="palette-list"
            className="min-h-14 flex-1 bg-transparent text-base text-fg outline-none placeholder:text-muted"
          />
          <kbd className="num hidden rounded border border-line px-1.5 py-0.5 text-[11px] text-muted sm:block">Esc</kbd>
        </div>
        <ul id="palette-list" ref={listRef} role="listbox" className="max-h-[50vh] overflow-y-auto p-2">
          {items.length === 0 && (
            <li className="px-3 py-8 text-center text-muted">{searching ? 'Searching…' : `No results for “${query}”.`}</li>
          )}
          {items.map((it, idx) => (
            <li key={it.key} role="presentation">
              {(idx === 0 || items[idx - 1].group !== it.group) && (
                <p className="px-3 pb-1 pt-2 text-[11px] font-medium uppercase tracking-wide text-muted">{it.group}</p>
              )}
              <button
                type="button"
                role="option"
                aria-selected={idx === safeActive}
                onMouseMove={() => setActive(idx)}
                onClick={() => go(it)}
                className={`flex min-h-11 w-full items-center justify-between gap-3 rounded-ctl px-3 text-left ${idx === safeActive ? 'bg-accent/10 text-accent' : 'text-fg-2'}`}
              >
                {it.render ? it.render() : (
                  <span className="min-w-0 flex-1"><span className="num block">{it.label}</span>{it.hint && <span className="block truncate text-xs text-muted">{it.hint}</span>}</span>
                )}
                {idx === safeActive && <CornerDownLeft size={14} aria-hidden />}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
