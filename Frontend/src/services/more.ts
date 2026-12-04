import type {
  AppSettings,
  Incident,
  IncidentDetail,
  ModelInfo,
  NetworkTopology,
  SettingsData,
  SettingsUpdate,
} from '../types'
import { alerts, incidents } from '../mocks/alerts'
import { modelInfo } from '../mocks/model'
import { buildTopology } from '../mocks/network'
import { interfaceOptions, settingsStore } from '../mocks/settings'
import { simulate } from './api'

/** Backend swap: GET /api/v1/network/topology */
export const getTopology = (): Promise<NetworkTopology> => simulate(buildTopology)

/** Backend swap: GET /api/v1/incidents/:id (includes its alerts). */
export const getIncidentDetail = (id: string): Promise<IncidentDetail> =>
  simulate(() => {
    const incident = incidents.find((i) => i.id === id)
    if (!incident) throw new Error(`Incident ${id} not found`)
    const ids = new Set(incident.alertIds)
    return { incident, alerts: alerts.filter((a) => ids.has(a.id)) }
  })

/** Backend swap: PATCH /api/v1/incidents/:id */
export const updateIncidentStatus = (id: string, status: Incident['status']): Promise<Incident> =>
  simulate(() => {
    const inc = incidents.find((i) => i.id === id)
    if (!inc) throw new Error(`Incident ${id} not found`)
    inc.status = status
    return { ...inc }
  })

/** Backend swap: GET /api/v1/model */
export const getModelInfo = (): Promise<ModelInfo> => simulate(() => modelInfo)

/** Backend swap: GET /api/v1/settings */
export const getSettings = (): Promise<SettingsData> =>
  simulate(() => ({ settings: { ...settingsStore, notifications: { ...settingsStore.notifications } }, interfaces: interfaceOptions }))

/**
 * Backend swap: PUT /api/v1/settings. `geminiApiKey` is write-only: the backend stores it
 * (encrypted, server-side) and only reports `geminiKeyConfigured` back. Never persist it in the browser.
 */
export const updateSettings = (update: SettingsUpdate): Promise<AppSettings> =>
  simulate(() => {
    const { geminiApiKey, ...rest } = update
    Object.assign(settingsStore, rest)
    if (geminiApiKey !== undefined) settingsStore.geminiKeyConfigured = geminiApiKey.trim().length > 0
    return { ...settingsStore, notifications: { ...settingsStore.notifications } }
  })
