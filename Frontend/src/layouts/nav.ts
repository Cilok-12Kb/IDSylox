import {
  Bell,
  BrainCircuit,
  Waypoints,
  Cpu,
  FileText,
  LayoutDashboard,
  MessageSquareText,
  Network,
  Settings,
  ShieldAlert,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Shown in the mobile bottom tab bar (PRD §11.1). */
  primary?: boolean
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, primary: true },
  { to: '/incidents', label: 'Incidents', icon: ShieldAlert, primary: true },
  { to: '/alerts', label: 'Alerts', icon: Bell, primary: true },
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/network', label: 'Network', icon: Network },
  { to: '/flows', label: 'Flows', icon: Waypoints },
  { to: '/hosts', label: 'Hosts', icon: Cpu },
  { to: '/model', label: 'Model', icon: BrainCircuit },
  { to: '/assistant', label: 'Assistant', icon: MessageSquareText },
  { to: '/settings', label: 'Settings', icon: Settings },
]
