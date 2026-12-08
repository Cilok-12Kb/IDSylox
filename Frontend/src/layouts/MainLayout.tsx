import { Ellipsis } from 'lucide-react'
import { motion } from 'motion/react'
import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { CommandPalette } from '../components/CommandPalette'
import { Logo } from '../components/Logo'
import { ReportToasts } from '../components/ReportToasts'
import { Toasts } from '../components/Toasts'
import { Topbar } from '../components/Topbar'
import { Backdrop, useRipple } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { getHealth } from '../services'
import { DUR, EASE, pageVariants } from '../theme/motion'
import { useApplyPreferences, useMotionAllowed } from '../theme/usePreferences'
import { NAV_ITEMS, type NavItem } from './nav'

const linkBase = 'flex min-h-11 items-center gap-3 rounded-ctl px-3 text-sm font-medium transition-colors'

/** Gradient active indicator. Shared layoutId: it glides between items instead of jumping. */
function ActiveBar({ axis }: { axis: 'x' | 'y' }) {
  const allowed = useMotionAllowed()
  return (
    <motion.span
      layoutId={axis === 'y' ? 'nav-bar-side' : 'nav-bar-bottom'}
      transition={{ duration: allowed ? DUR.base : 0, ease: EASE }}
      className={axis === 'y' ? 'grad-line-y absolute inset-y-2 left-0 w-0.5 rounded-full' : 'grad-line-x absolute inset-x-4 top-0 h-0.5 rounded-full'}
      aria-hidden
    />
  )
}

/** Sidebar item with click ripple (clipped by overflow-hidden) and the gliding active bar. */
function SideLink({ to, label, icon: Icon }: { to: string; label: string; icon: NavItem['icon'] }) {
  const { onPointerDown, ripples } = useRipple()
  return (
    <NavLink
      to={to}
      end={to === '/'}
      title={label}
      onPointerDown={onPointerDown}
      className={({ isActive }) => `${linkBase} relative justify-center overflow-hidden xl:justify-start ${isActive ? 'bg-active text-fg' : 'text-fg-2 hover:bg-hover hover:text-fg'}`}
    >
      {({ isActive }) => (
        <>
          {isActive && <ActiveBar axis="y" />}
          <Icon size={18} aria-hidden />
          <span className="hidden xl:inline">{label}</span>
          <span className="sr-only xl:hidden">{label}</span>
          {ripples}
        </>
      )}
    </NavLink>
  )
}

/** Desktop: full sidebar. Tablet (md): icon rail. Phone: hidden (bottom tabs instead). */
function Sidebar() {
  const { data: health } = useAsync(getHealth)
  const sourceNote = health?.liveSource === 'replay' ? 'replay data' : 'mock data'
  return (
    <aside className="glass-2 hidden w-16 shrink-0 flex-col !rounded-none !border-y-0 !border-l-0 md:flex xl:w-60">
      <div className="flex h-16 items-center justify-center border-b border-line xl:justify-start xl:px-4">
        <span className="xl:hidden"><Logo variant="mark" /></span>
        <span className="hidden xl:block"><Logo variant="horizontal" size={28} /></span>
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto p-2 xl:p-3" aria-label="Main">
        {NAV_ITEMS.map((item) => <SideLink key={item.to} {...item} />)}
      </nav>
      <p className="num hidden border-t border-line p-4 text-xs text-muted xl:block">v0.2 · {sourceNote}</p>
    </aside>
  )
}

function BottomTabs() {
  const [moreOpen, setMoreOpen] = useState(false)
  const primary = NAV_ITEMS.filter((n) => n.primary)
  const more = NAV_ITEMS.filter((n) => !n.primary)
  const tab = 'relative flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 text-[11px]'
  return (
    <nav className="glass-2 fixed inset-x-0 bottom-0 z-20 !rounded-none !border-x-0 !border-b-0 md:hidden" aria-label="Main">
      {moreOpen && (
        <div className="grid grid-cols-2 gap-1 border-b border-line p-2">
          {more.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={() => setMoreOpen(false)} className={({ isActive }) => `${linkBase} ${isActive ? 'bg-active text-fg' : 'text-fg-2'}`}>
              <Icon size={18} aria-hidden />{label}
            </NavLink>
          ))}
        </div>
      )}
      <div className="flex">
        {primary.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} onClick={() => setMoreOpen(false)} className={({ isActive }) => `${tab} ${isActive ? 'text-fg' : 'text-dim'}`}>
            {({ isActive }) => (
              <>
                {isActive && <ActiveBar axis="x" />}
                <Icon size={20} aria-hidden />{label}
              </>
            )}
          </NavLink>
        ))}
        <button type="button" aria-expanded={moreOpen} onClick={() => setMoreOpen((o) => !o)} className={`${tab} ${moreOpen ? 'text-fg' : 'text-dim'}`}>
          <Ellipsis size={20} aria-hidden />More
        </button>
      </div>
    </nav>
  )
}

/**
 * Page transition: every card/header fades + slides 8px (base) with a 40ms stagger.
 * `motion` entrance on the wrapper's CHILDREN via the shared stagger (see theme/motion.ts), so
 * no ancestor of a glass card ever has opacity < 1 (that would disable its backdrop blur).
 * Exit animation is intentionally skipped: it would require the old page to stay mounted.
 */
function PageTransition({ children }: { children: React.ReactNode }) {
  const allowed = useMotionAllowed()
  return (
    <motion.div variants={pageVariants} initial={allowed ? 'hidden' : false} animate="show">
      {children}
    </motion.div>
  )
}

export function MainLayout() {
  const { pathname } = useLocation()
  const [paletteOpen, setPaletteOpen] = useState(false)
  useApplyPreferences()
  const closePalette = useCallback(() => setPaletteOpen(false), [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((o) => !o)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <div className="flex h-full">
      <Backdrop />
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onOpenPalette={() => setPaletteOpen(true)} />
        <main className="flex-1 overflow-y-auto p-4 pb-24 md:p-5 md:pb-5 xl:p-6">
          <div className="mx-auto w-full max-w-[1600px]">
            <ErrorBoundary resetKey={pathname}>
              <PageTransition key={pathname}>
                <Outlet />
              </PageTransition>
            </ErrorBoundary>
          </div>
        </main>
      </div>
      <BottomTabs />
      <Toasts />
      <ReportToasts />
      <CommandPalette key={String(paletteOpen)} open={paletteOpen} onClose={closePalette} />
    </div>
  )
}

