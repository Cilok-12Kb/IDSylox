import type { Alert, AssistantReply } from '../types'
import { alerts } from './alerts'
import { TEMPLATES, type ClassTemplate, type Step } from './assistantTemplates'

export type Intent = 'explain' | 'mitigate' | 'report' | 'false_positive' | 'other'

export function detectIntent(text: string): Intent {
  const q = text.toLowerCase()
  if (q.includes('false positive') || q.includes('salah deteksi')) return 'false_positive'
  if (q.includes('laporan') || q.includes('report')) return 'report'
  if (q.includes('mitigasi') || q.includes('mitigat') || q.includes('block') || q.includes('blokir')) return 'mitigate'
  if (q.includes('jelaskan') || q.includes('explain') || q.includes('why') || q.includes('kenapa')) return 'explain'
  return 'other'
}

function pickTemplate(cls: string): ClassTemplate {
  if (cls === 'DoS' || cls === 'Reconnaissance' || cls === 'Exploits' || cls === 'Backdoor') return TEMPLATES[cls]
  return TEMPLATES.generic
}

const pct = (n: number) => `${(n * 100).toFixed(1)}%`
const section = (title: string, text: string) => `## ${title}\n${text}\n`

function stepsMd(steps: Step[]): string {
  return steps
    .map((s, i) => `${i + 1}. **${s.title}** — ${s.detail}${s.cmd ? `\n\n\`\`\`bash\n${s.cmd}\n\`\`\`\n` : ''}`)
    .join('\n')
}

const APPROVAL = '> Semua langkah memerlukan persetujuan analis. Asisten tidak menjalankan aksi apa pun.'

export function fullReport(a: Alert): string {
  const t = pickTemplate(a.attackClass)
  return [
    `# Incident Report: ${a.attackClass} dari ${a.srcIp}\n`,
    section('Ringkasan', `Alert \`${a.id}\` diklasifikasikan **${a.attackClass}** (severity **${a.severity}**) dengan confidence **${pct(a.confidence)}**. ${t.summary}`),
    section('Kemungkinan Dampak', t.impact.map((x) => `- ${x}`).join('\n')),
    section('Indikator (IOC)', t.iocs(a).map((x) => `- ${x}`).join('\n')),
    section('Langkah Mitigasi', `${stepsMd(t.steps(a))}\n${APPROVAL}`),
    section('Rekomendasi Lanjutan', t.followups.map((x) => `- ${x}`).join('\n')),
  ].join('\n')
}

function body(intent: Intent, a: Alert | undefined, text: string): string {
  if (!a) return 'Saya belum memiliki konteks alert. Buka asisten dari halaman detail alert.\n\n_(mock)_'
  const t = pickTemplate(a.attackClass)
  switch (intent) {
    case 'report':
    case 'explain':
      return fullReport(a)
    case 'mitigate':
      return section('Langkah Mitigasi', `${stepsMd(t.steps(a))}\n${APPROVAL}`)
    case 'false_positive': {
      const low = a.confidence < 0.8
      return section(
        'Penilaian False Positive',
        `Confidence model **${pct(a.confidence)}** — ${low ? 'relatif rendah, **kemungkinan false positive cukup besar**.' : 'tinggi, false positive **kurang mungkin**.'}\n\n- ${t.fpNote}\n- Cek apakah \`${a.srcIp}\` adalah aset yang dikenal.\n- Bandingkan dengan probabilitas kelas lain di detail alert.\n\nBila terbukti salah, ubah status menjadi *False Positive*.`,
      )
    }
    default:
      return `Saya dapat membantu untuk alert \`${a.id}\` (${a.attackClass}). Pertanyaan Anda: “${text}”.\n\nCoba: **jelaskan alert**, **langkah mitigasi**, **buat laporan insiden**, atau **apakah ini false positive**.`
  }
}

/** Mock of the future backend assistant endpoint (Gemini is called server-side). */
export function buildAssistantReply(alertId: string | undefined, message: string): AssistantReply {
  const alert = alertId ? alerts.find((a) => a.id === alertId) : undefined
  const intent = detectIntent(message)
  return {
    message: {
      id: `msg-${Date.now()}`,
      role: 'assistant',
      content: body(intent, alert, message),
      timestamp: new Date().toISOString(),
    },
    reportable: Boolean(alert) && (intent === 'report' || intent === 'explain'),
  }
}
