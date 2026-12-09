import type {
  AppSettings,
  HealthInfo,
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
import { USE_MOCK, confirmHeader, request } from './http'

/** GET /health: model state and data source (replay | mock). */
export const getHealth = (): Promise<HealthInfo> =>
  USE_MOCK
    ? Promise.resolve({ status: 'ok', model: 'ready', liveSource: 'mock', liveSourceInfo: null })
    : request<HealthInfo>('/health')

/** GET /network/topology */
export const getTopology = (): Promise<NetworkTopology> =>
  USE_MOCK ? simulate(buildTopology) : request<NetworkTopology>('/network/topology')

/** GET /incidents/:id (includes its alerts). */
export const getIncidentDetail = (id: string): Promise<IncidentDetail> =>
  USE_MOCK
    ? simulate(() => {
        const incident = incidents.find((i) => i.id === id)
        if (!incident) throw new Error(`Incident ${id} not found`)
        const ids = new Set(incident.alertIds)
        return { incident, alerts: alerts.filter((a) => ids.has(a.id)) }
      })
    : request<IncidentDetail>(`/incidents/${encodeURIComponent(id)}`)

/** PATCH /incidents/:id */
export const updateIncidentStatus = (id: string, status: Incident['status']): Promise<Incident> =>
  USE_MOCK
    ? simulate(() => {
        const inc = incidents.find((i) => i.id === id)
        if (!inc) throw new Error(`Incident ${id} not found`)
        inc.status = status
        return { ...inc }
      })
    : request<Incident>(`/incidents/${encodeURIComponent(id)}`, { method: 'PATCH', body: { status } })

/** GET /model — REAL metrics from the research model artifacts (the mock is only for VITE_USE_MOCK=true). */
export const getModelInfo = (): Promise<ModelInfo> =>
  USE_MOCK ? simulate(() => modelInfo) : request<ModelInfo>('/model')

const cloneSettings = (): AppSettings => ({ ...settingsStore, notifications: { ...settingsStore.notifications } })

/** GET /settings */
export const getSettings = (): Promise<SettingsData> =>
  USE_MOCK
    ? simulate(() => ({ settings: cloneSettings(), interfaces: interfaceOptions }))
    : request<SettingsData>('/settings')

/**
 * PUT /settings. Needs the current password (X-Confirm-Password header). `geminiApiKey` is write-only: it is sent once and only
 * `geminiKeyConfigured` comes back. Never persist it in the browser.
 */
export const updateSettings = async (update: SettingsUpdate, password: string): Promise<AppSettings> => {
  if (!USE_MOCK) return request<AppSettings>('/settings', { method: 'PUT', body: update, headers: confirmHeader(password) })
  return simulate(() => {
    const { geminiApiKey, ...rest } = update
    Object.assign(settingsStore, rest)
    if (geminiApiKey !== undefined) settingsStore.geminiKeyConfigured = geminiApiKey.trim().length > 0
    return cloneSettings()
  })
}
