import type { AppSettings } from '../types'

export const interfaceOptions = [
  { id: 'vboxnet0', label: 'Host-only adapter · 192.168.56.0/24 (lab)' },
  { id: 'eth0', label: 'Ethernet · LAN' },
  { id: 'lo', label: 'Loopback' },
]

/** In-memory settings store. Backend swap: GET/PUT /api/v1/settings. */
export const settingsStore: AppSettings = {
  monitoredInterface: 'vboxnet0',
  confidenceThreshold: 0.7,
  notifications: { critical: true, high: true, push: false, emailDigest: false },
  theme: 'dark',
  geminiKeyConfigured: false,
}
