import { Bell, LogOut, Radio, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/context'
import { SEVERITY_TEXT } from '../constants'
import { useAsync } from '../hooks/useAsync'
import { getNotifications, getSensorStatus, useLiveStatus } from '../services'
import { DataSourceBadge } from './DataSourceBadge'
import { Logo } from './Logo'
import { GooLive } from './ui'

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <time className="num hidden whitespace-nowrap text-fg-2 lg:block" dateTime={now.toISOString()}>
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

function ProfileMenu() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [])
  if (!user) return null
  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-label="Account menu"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-11 items-center gap-2.5 rounded-ctl px-1 hover:bg-hover"
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-active font-medium text-fg-2" aria-hidden>
          {user.name.charAt(0)}
        </span>
        <span className="hidden text-left leading-tight md:block">
          <span className="block font-medium">{user.name}</span>
          <span className="block text-xs capitalize text-muted">{user.role}</span>
        </span>
      </button>
      {open && (
        <div role="menu" className="glass-pop absolute right-0 z-30 mt-2 w-64 max-w-[calc(100vw-2rem)] overflow-hidden">
          <div className="border-b border-line px-4 py-3">
            <p className="font-medium">{user.name}</p>
            <p className="truncate text-xs text-muted">{user.email}</p>
            <span className="mt-2 inline-block rounded-full bg-active px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide text-fg-2">{user.role}</span>
          </div>
          <button type="button" role="menuitem" onClick={() => void signOut()} className="flex min-h-11 w-full items-center gap-2 px-4 text-left text-fg-2 hover:bg-hover hover:text-fg">
            <LogOut size={16} aria-hidden /> Sign out
          </button>
        </div>
      )}
    </div>
  )
}
function ConnectionBadge() {
  const status = useLiveStatus()
  const ok = status === 'connected'
  const label = ok ? 'Connected' : status === 'connecting' ? 'Connecting\u2026' : 'Disconnected'
  return (
    <span
      role="status"
      aria-label={`Live feed: ${label}`}
      className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${ok ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      <span className="hidden sm:inline">{label}</span>
    </span>
  )
}

export function Topbar({ onOpenPalette }: { onOpenPalette: () => void }) {
  const { data: sensor } = useAsync(getSensorStatus)
  const live = sensor?.state === 'live'
  return (
    <header className="glass-2 sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-3 !rounded-none !border-x-0 !border-t-0 px-4 lg:px-6">
      <div className="lg:hidden">
        <Logo variant="mark" />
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
        <DataSourceBadge />
        <ConnectionBadge />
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
        <ProfileMenu />
      </div>
    </header>
  )
}
