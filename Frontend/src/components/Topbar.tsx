import { Bell, Radio, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { SEVERITY_TEXT } from '../constants'
import { useAsync } from '../hooks/useAsync'
import { getCurrentUser, getNotifications, getSensorStatus } from '../services'
import { Logo } from './Logo'
import { GooLive } from './ui'

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <time className="num hidden text-fg-2 sm:block" dateTime={now.toISOString()}>
      {now.toISOString().slice(0, 19).replace('T', ' ')} UTC
    </time>
  )
}

function Notifications() {
  const { data } = useAsync(getNotifications)
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  const unread = data?.filter((n) => !n.read).length ?? 0
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-label={`Notifications, ${unread} unread`}
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="glass-ctl relative flex h-11 w-11 items-center justify-center text-fg-2"
      >
        <Bell size={18} aria-hidden />
        {unread > 0 && (
          <span className="num absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-sev-critical-bg px-1 text-[10px] text-sev-critical-fg">
            {unread}
          </span>
        )}
      </button>
      {open && (
        <div className="glass-pop absolute right-0 z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden">
          <p className="border-b border-line px-4 py-2.5 font-medium">Notifications</p>
          <ul>
            {data?.map((n) => (
              <li key={n.id} className="border-b border-line px-4 py-2.5 last:border-0">
                <p className={n.read ? 'text-muted' : 'text-fg'}>{n.title}</p>
                <p className={`text-xs uppercase ${SEVERITY_TEXT[n.severity]}`}>{n.severity}</p>
              </li>
            )) ?? <li className="px-4 py-3 text-muted">Loading…</li>}
          </ul>
        </div>
      )}
    </div>
  )
}

export function Topbar({ onOpenPalette }: { onOpenPalette: () => void }) {
  const { data: sensor } = useAsync(getSensorStatus)
  const { data: user } = useAsync(getCurrentUser)
  const live = sensor?.state === 'live'
  return (
    <header className="glass-2 sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-3 !rounded-none !border-x-0 !border-t-0 px-4 lg:px-6">
      <div className="lg:hidden">
        <Logo />
      </div>
      <div
        className={`hidden items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium lg:flex ${live ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}
        role="status"
      >
        {live ? <GooLive /> : <Radio size={14} aria-hidden />}
        <span>Sensor: {sensor ? (live ? 'Live' : sensor.state) : '…'}</span>
        {sensor && <span className="num text-muted">{sensor.name}</span>}
      </div>
      <div className="flex items-center gap-2 sm:gap-3">
        <span
          className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium lg:hidden ${live ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}
        >
          <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
          {live ? 'Live' : '…'}
        </span>
        <button
          type="button"
          onClick={onOpenPalette}
          aria-label="Open command palette"
          className="glass-ctl flex min-h-11 items-center gap-2 px-3 text-muted md:min-w-48"
        >
          <Search size={16} aria-hidden />
          <span className="hidden md:inline">Search…</span>
          <kbd className="num ml-auto hidden rounded border border-line px-1.5 text-[11px] lg:block">Ctrl K</kbd>
        </button>
        <Clock />
        <Notifications />
        <div className="flex items-center gap-2.5">
          <span
            className="flex h-9 w-9 items-center justify-center rounded-full bg-active font-medium text-fg-2"
            aria-hidden
          >
            {user?.name.charAt(0) ?? '?'}
          </span>
          <div className="hidden leading-tight md:block">
            <p className="font-medium">{user?.name ?? '…'}</p>
            <p className="text-xs capitalize text-muted">{user?.role}</p>
          </div>
        </div>
      </div>
    </header>
  )
}
