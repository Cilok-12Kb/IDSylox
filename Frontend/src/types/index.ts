/** Urutan WAJIB sama dengan Backend/models/model_config.json["class_names"]. */
export const ATTACK_CLASSES = [
  'Benign',
  'Analysis',
  'Backdoor',
  'DoS',
  'Exploits',
  'Fuzzers',
  'Generic',
  'Reconnaissance',
  'Shellcode',
  'Worms',
] as const
export type AttackClass = (typeof ATTACK_CLASSES)[number]

export type Severity = 'critical' | 'high' | 'medium' | 'low'
export type Protocol = 'TCP' | 'UDP' | 'ICMP'
export type AlertStatus = 'new' | 'investigating' | 'resolved' | 'false_positive'
export const ALERT_STATUSES: AlertStatus[] = ['new', 'investigating', 'resolved', 'false_positive']
export type SortDir = 'asc' | 'desc'
export type AlertSortKey = 'timestamp' | 'severity' | 'attackClass' | 'confidence' | 'status'
export type IncidentStatus = 'open' | 'investigating' | 'mitigated' | 'closed'
export type HostRole = 'attacker' | 'server' | 'host' | 'sensor'
export type HostStatus = 'online' | 'offline' | 'under_attack'

export interface Flow {
  id: string
  timestamp: string // ISO 8601
  srcIp: string
  dstIp: string
  srcPort: number
  dstPort: number
  protocol: Protocol
  l7Proto: string
  inBytes: number
  outBytes: number
  inPkts: number
  outPkts: number
  durationMs: number
  label: AttackClass // ground-truth label (dataset)
  predictedClass: AttackClass
  confidence: number // 0..1
  /** Replay only: the dataset label, shown for honesty. NEVER used as the prediction. */
  groundTruth?: AttackClass
  source?: 'replay'
}

export interface Prediction {
  flowId: string
  predictedClass: AttackClass
  confidence: number
  probabilities: Record<AttackClass, number>
}

export interface Alert {
  id: string
  flowId: string
  timestamp: string
  srcIp: string
  dstIp: string
  srcPort: number
  dstPort: number
  protocol: Protocol
  attackClass: Exclude<AttackClass, 'Benign'>
  severity: Severity
  confidence: number
  status: AlertStatus
  incidentId: string | null
}

export interface NetflowFeature {
  name: string
  value: number | string
}

export interface AlertDetail {
  alert: Alert
  flow: Flow
  /** All NetFlow features of the flow, as shown to the model pipeline. */
  features: NetflowFeature[]
  /** Other flows from the same source IP (excluding this one), newest first. */
  related: Flow[]
  prediction: Prediction
  /**
   * Preprocessed value (0..1) of every model feature, in the same order as
   * `pixelMap.features`. The viewer maps these to pixels through pixelMap.json.
   */
  featureValues: number[]
  /** Class order of `prediction.probabilities`, as reported by the backend. */
  classNames: AttackClass[]
  /** Replay only: dataset label of the flow ("Ground truth (replay)"). */
  groundTruth?: AttackClass
  /** Pipeline warnings (e.g. `unknown_category:PROTOCOL=250`, `fallback_median:IN_BYTES`). */
  warnings?: string[]
  source?: 'replay'
  /** Heuristic summary (NOT a model explanation). */
  explanation?: HeuristicExplanation
  /** True when the backend's feature-order hash differs from pixelMap.json: the image is not drawn. */
  featureOrderMismatch?: boolean
}

export interface HeuristicExplanation {
  label: 'heuristic'
  topContributions: { feature: string; value: number; score: number }[]
  activeCategorical: string[]
}

export interface HealthInfo {
  status: 'ok'
  model: 'loading' | 'ready' | 'error'
  liveSource: 'mock' | 'replay'
  liveSourceInfo: {
    file: string
    rows: number
    skipped: number
    fallback: boolean
    label: string
    classDistribution: Record<string, number>
  } | null
}

export interface Incident {
  id: string
  title: string
  attackClass: Exclude<AttackClass, 'Benign'>
  severity: Severity
  status: IncidentStatus
  srcIp: string
  dstIp: string
  startedAt: string
  endedAt: string
  alertIds: string[]
  alertCount: number
  mitre: { id: string; name: string }[]
  summary: string
  /** 'correlation' = built by the correlator; 'ai_report' = saved from the assistant (needs analyst review). */
  source?: 'correlation' | 'ai_report'
  /** Markdown report body, present for AI-generated reports. */
  report?: string
  /** Structured AI report (null when the template fallback was used). */
  reportData?: IncidentReportData | null
  reportMeta?: ReportMeta
}

export type EvidenceSource = 'prediction' | 'flow' | 'heuristic' | 'model_metrics' | 'pipeline_warning'

/** Structured incident report returned by the backend (validated server-side). */
export interface IncidentReportData {
  title: string
  summary: string
  severity: Severity
  /** Built by the server from real data, never by the LLM. */
  timeline: { time: string; event: string }[]
  affectedHosts: string[]
  evidence: { description: string; source: EvidenceSource }[]
  recommendedActions: { order: number; action: string; labEnvironment: boolean; rationale: string }[]
  modelLimitations: string
  analystNotes: string
}

export interface ReportMeta {
  aiGenerated: boolean
  model: string | null
  fallback: boolean
  reason: string | null
}

export interface Host {
  id: string
  hostname: string
  ip: string
  role: HostRole
  os: string
  status: HostStatus
  flowsPerSec: number
  alerts24h: number
  lastSeen: string
}

export interface TrafficPoint {
  timestamp: string // per minute
  benign: number // flows during this minute
  malicious: number // flows during this minute
  flowsPerSec: number
  bytesPerSec: number
  alerts: number
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

export interface AlertQuery {
  page?: number
  pageSize?: number
  /** Matches source or destination IP (substring). */
  ip?: string
  /** Only alerts newer than now - sinceMs. */
  sinceMs?: number
  sortBy?: AlertSortKey
  sortDir?: SortDir
  severity?: Severity
  attackClass?: AttackClass
  status?: AlertStatus
  search?: string
}

export interface FlowQuery {
  page?: number
  pageSize?: number
  predictedClass?: AttackClass
  search?: string
}

export interface IncidentQuery {
  status?: IncidentStatus
  severity?: Severity
  attackClass?: AttackClass
}

export type ChatRole = 'user' | 'assistant'
export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  timestamp: string
}

/** Result of the local mock template (used by mocks/assistantReply.ts). */
export interface AssistantReply {
  message: ChatMessage
  /** True when the reply is a full report that can be saved as an incident. */
  reportable: boolean
}

/** One stored message of GET /assistant/history (a thread per user + alert). */
export interface HistoryMessage {
  id: string
  /** Cursor for older pages (`before`). */
  seq: number
  author: ChatRole
  content: string
  timestamp: string
  intent: ChatIntent | null
  language: 'en' | 'id'
  provider: LlmProviderName | null
  model: string | null
  cached: boolean
  fallback: boolean
  reason: FallbackReason | null
  truncated: boolean
  outOfScopeIp: boolean
  /** Replaced by a Regenerate; only returned when asked for with includeSuperseded. */
  superseded?: boolean
}

export interface HistoryPage {
  alertId: string | null
  messages: HistoryMessage[]
  hasMore: boolean
}

/** Answer mode chosen by the UI (quick action), never guessed from the text. */
export type ChatIntent = 'explain' | 'mitigate' | 'false_positive' | 'free'

/** GET /assistant/status. Never contains the API key. */
export type LlmProviderName = 'none' | 'ollama' | 'gemini'

export interface AssistantStatus {
  provider: LlmProviderName
  model: string | null
  configured: boolean
  enabled: boolean
  /** null = not applicable / unknown; false = provider configured but unreachable or model missing. */
  available: boolean | null
  unavailableReason: string | null
  local: boolean
  privacy: string
  effectiveConfig: Record<string, unknown>
  lastError: { reason: string; at: string; retryAt: string | null } | null
}

export type FallbackReason =
  | 'disabled'
  | 'not_configured'
  | 'local_unavailable'
  | 'model_missing'
  | 'busy'
  | 'timeout'
  | 'quota'
  | 'upstream_error'
  | 'auth_error'
  | 'blocked'
  | 'invalid_output'

/** Server-Sent Events from POST /assistant/chat. */
export type AssistantEvent =
  | { type: 'delta'; text: string }
  | {
      type: 'done'
      messageId: string
      fallback: boolean
      reason: FallbackReason | null
      reportable: boolean
      model: string | null
      provider: LlmProviderName | null
      local: boolean
      outOfScopeIpDetected: boolean
      /** The answer hit the token limit and was cut off. */
      truncated: boolean
      /** Served from the 15-minute answer cache (no model call). */
      cached: boolean
      retryAfter: number | null
    }
  | { type: 'error'; code: string; message: string }

export interface SensorStatus {
  state: 'live' | 'paused' | 'offline'
  name: string
  lastFlowAt: string
}

export interface UserProfile {
  name: string
  email: string
}

export interface NotificationItem {
  id: string
  title: string
  severity: Severity
  timestamp: string
  read: boolean
}

export interface Kpi {
  key: 'flows' | 'attacks' | 'critical' | 'accuracy' | 'latency'
  label: string
  value: number
  unit?: string
  decimals: number
  changePct: number
  /** true when an increase is bad (attacks, critical, latency). */
  higherIsWorse: boolean
  spark: number[]
  /** Short explanation shown in an info tooltip. */
  hint?: string
  /** Companion metrics shown next to the main value (macro-F1 and MCC beside accuracy). */
  secondary?: { label: string; value: number; unit?: string; decimals: number }[]
}

export interface TopAttacker {
  ip: string
  alerts: number
  topClass: AttackClass
}

export interface TopPort {
  port: number
  service: string
  alerts: number
}

export interface DashboardData {
  kpis: Kpi[]
  traffic: TrafficPoint[]
  classDistribution: { attackClass: AttackClass; count: number }[]
  recentAlerts: Alert[]
  topAttackers: TopAttacker[]
  topPorts: TopPort[]
}

export interface LiveUpdate {
  flow: Flow
  alert: Alert | null
  data: DashboardData
}

export type NodeKind = 'router' | 'ids' | 'server' | 'attacker'

export interface NetworkNode {
  id: string
  kind: NodeKind
  label: string
  ip?: string
  os: string
  status: HostStatus
  /** True while this node is the source of open (new/investigating) alerts. */
  attacking: boolean
  flowsPerSec: number
  flowCount: number
  alertCount: number
  recentAlerts: Alert[]
}

export interface NetworkLink {
  id: string
  from: string
  to: string
  attacking: boolean
  flowsPerSec: number
  alertCount: number
}

export interface NetworkTopology {
  nodes: NetworkNode[]
  links: NetworkLink[]
  updatedAt: string
}

export interface IncidentDetail {
  incident: Incident
  alerts: Alert[]
}

export interface ClassMetrics {
  attackClass: AttackClass
  precision: number
  recall: number
  f1: number
  support: number
  prAuc: number
}

export interface ModelLayer {
  name: string
  type: string
  output: string
  params: number
}

export interface ModelDiagnosis {
  attackClass: AttackClass
  nTest: number
  correctPct: number
  passedAsBenignPct: number
  confusedToOtherAttackPct: number
  mostConfusedWith: AttackClass | null
}

export interface ModelRepresentation {
  type: 'adaptive-resolution flow-as-image'
  imgRows: number
  imgCols: number
  channels: number
  colormap: string
  /** config_hash of image_config.json (identifies the feature-to-pixel mapping). */
  mappingHash: string
  importantZone: { gridSize: number; pixels: number }
  blockSize: number
  nImportantFeatures: number
  nRegularFeatures: number
  nPaddingPixels: number
  nFeatures: number
}

export interface ModelInfo {
  /** Class order of `confusion` and `metrics`, as reported by the backend. Always index through this. */
  classNames: AttackClass[]
  name: string
  version: string
  framework: string
  fileName: string
  fileSizeMb: number
  trainedAt: string
  /** 'training-gpu' = benchmark from training, NOT this server's CPU. */
  latency: { valueMs: number; batch64Ms?: number; device: 'training-gpu' | 'backend-cpu' }
  dataset: { name: string; samples: number; train: number; validation: number; test: number; features: number }
  architecture: { input: string; layers: ModelLayer[]; totalParams: number }
  metrics: ClassMetrics[]
  overall: { accuracy: number; macroPrecision: number; macroRecall: number; macroF1: number }
  /** confusion[actual][predicted], class order = `classNames`. */
  confusion: number[][]
  extra?: {
    headline: { weightedF1: number; mcc: number; rocAucOvrMacro: number; prAucMacro: number; epochs: number; trainTimeSec: number }
    diagnosis: ModelDiagnosis[]
    representation: ModelRepresentation
  }
}

export type ThemePref = 'dark' | 'light' | 'system'

export interface AppSettings {
  monitoredInterface: string
  confidenceThreshold: number
  notifications: { critical: boolean; high: boolean; push: boolean; emailDigest: boolean }
  theme: ThemePref
  /** Only whether a key exists on the backend; the key itself is never returned. */
  geminiKeyConfigured: boolean
}

export interface SettingsData {
  settings: AppSettings
  interfaces: { id: string; label: string }[]
}

export type SettingsUpdate = Partial<Omit<AppSettings, 'geminiKeyConfigured'>> & {
  /** Write-only. Sent to the backend once; never stored or read back by the frontend. */
  geminiApiKey?: string
}

/** Authenticated user (auth service). */
export interface User {
  id: string
  name: string
  email: string
}
