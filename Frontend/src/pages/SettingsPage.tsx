import { Settings } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import pkg from '../../package.json'
import { ApiKeyField } from '../components/ApiKeyField'
import { AssistantStatusCard } from '../components/AssistantStatusCard'
import { ConfirmPasswordDialog } from '../components/ConfirmPasswordDialog'
import { Logo } from '../components/Logo'
import { Toggle } from '../components/Toggle'
import { usePreference, useSystemReducedMotion } from '../theme/usePreferences'
import { Card, ErrorState, Skeleton, PageHeader } from '../components/ui'
import { getSettings, updateSettings } from '../services'
import type { AppSettings, SettingsData, ThemePref } from '../types'

const ctl = 'min-h-11 w-full glass-ctl px-3 text-fg'

export function SettingsPage() {
  const [data, setData] = useState<SettingsData | null>(null)
  const [draft, setDraft] = useState<AppSettings | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [solid, setSolid] = usePreference('solidSurfaces')
  const [reduceMotion, setReduceMotion] = usePreference('reduceMotion')
  const [waterEffects, setWaterEffects] = usePreference('waterEffects')
  const systemReduced = useSystemReducedMotion()

  const load = useCallback(() => {
    getSettings().then((d) => { setData(d); setDraft(d.settings) }, (e: Error) => setErr(e.message))
  }, [])
  useEffect(load, [load])

  // Theme is a dummy preference: it only toggles a class on <html>.
  useEffect(() => {
    if (!draft) return
    document.documentElement.classList.toggle('dark', draft.theme !== 'light')
  }, [draft])

  if (err) return <ErrorState message={err} onRetry={() => { setErr(null); load() }} />
  if (!data || !draft) return <div className="space-y-4" aria-busy="true"><Skeleton className="h-10 w-48" /><Skeleton className="h-64" /><Skeleton className="h-48" /></div>

  const set = <K extends keyof AppSettings>(k: K, v: AppSettings[K]) => setDraft({ ...draft, [k]: v })
  const setNotif = (k: keyof AppSettings['notifications'], v: boolean) =>
    setDraft({ ...draft, notifications: { ...draft.notifications, [k]: v } })

  // Called by the password dialog: errors propagate so the dialog stays open and shows them.
  const save = async (password: string) => {
    const saved = await updateSettings({
      monitoredInterface: draft.monitoredInterface,
      confidenceThreshold: draft.confidenceThreshold,
      notifications: draft.notifications,
      theme: draft.theme,
      ...(apiKey.trim() ? { geminiApiKey: apiKey.trim() } : {}),
    }, password)
    setApiKey('') // never keep the secret in the browser after sending it
    setDraft(saved)
    setNotice('Settings saved.')
    setConfirming(false)
  }

  return (
    <div className="max-w-3xl space-y-4">
      <PageHeader icon={Settings} title="Settings" subtitle="Dummy settings. Nothing here affects a real sensor yet." />

      <Card title="Monitoring">
        <div className="space-y-4">
          <label className="block space-y-1.5">
            <span className="text-fg-2">Monitored network interface</span>
            <select className={ctl} value={draft.monitoredInterface} onChange={(e) => set('monitoredInterface', e.target.value)}>
              {data.interfaces.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}
            </select>
          </label>
          <label className="block space-y-1.5">
            <span className="flex justify-between text-fg-2">Confidence threshold <span className="num text-fg">{(draft.confidenceThreshold * 100).toFixed(0)}%</span></span>
            <input type="range" min={0.5} max={0.99} step={0.01} value={draft.confidenceThreshold} onChange={(e) => set('confidenceThreshold', Number(e.target.value))} className="h-11 w-full accent-accent" />
            <span className="block text-xs text-muted">Predictions below this confidence will not raise an alert.</span>
          </label>
        </div>
      </Card>

      <Card title="Notifications">
        <Toggle label="Critical alerts" checked={draft.notifications.critical} onChange={(v) => setNotif('critical', v)} />
        <Toggle label="High alerts" checked={draft.notifications.high} onChange={(v) => setNotif('high', v)} />
        <Toggle label="Browser push" hint="Requires permission in a later phase" checked={draft.notifications.push} onChange={(v) => setNotif('push', v)} />
        <Toggle label="Daily email digest" checked={draft.notifications.emailDigest} onChange={(v) => setNotif('emailDigest', v)} />
      </Card>

      <Card title="AI assistant">
        <AssistantStatusCard />
      </Card>

      <Card title="Gemini API key">
        <ApiKeyField configured={draft.geminiKeyConfigured} value={apiKey} onChange={setApiKey} />
      </Card>

      <Card title="Appearance">
        <div role="radiogroup" aria-label="Theme" className="flex flex-wrap gap-2">
          {(['dark', 'light', 'system'] as ThemePref[]).map((t) => (
            <button key={t} type="button" role="radio" aria-checked={draft.theme === t} onClick={() => set('theme', t)} className={`min-h-11 rounded-ctl border px-4 capitalize ${draft.theme === t ? 'border-fg bg-active text-fg' : 'border-line text-fg-2'}`}>{t}</button>
          ))}
        </div>
        <p className="mt-2 text-xs text-muted">Dummy: only the dark theme is designed (PRD §11); light has no styles yet.</p>
        <div className="mt-3 border-t border-line pt-3">
          <Toggle label="Kurangi transparansi" hint="Ganti semua permukaan kaca menjadi solid (lebih mudah dibaca, lebih ringan)" checked={solid} onChange={setSolid} />
          <Toggle label="Kurangi animasi" hint={systemReduced ? 'Sistem Anda sudah meminta animasi dikurangi; pengaturan ini tetap dihormati.' : 'Matikan semua animasi dan transisi'} checked={reduceMotion} onChange={setReduceMotion} />
          <Toggle label="Efek gelembung & air" hint="Gelembung latar, riak, dan cairan pada indikator" checked={waterEffects} onChange={setWaterEffects} />
        </div>
      </Card>

      <Card title="About IDSylox">
        <div className="flex flex-col items-center gap-4 text-center sm:flex-row sm:items-start sm:text-left">
          <Logo variant="stacked" size={96} tagline />
          <div className="space-y-3 text-fg-2">
            <p className="num text-xs text-muted">Version {pkg.version}</p>
            <p>
              The Pixel Shield is the model&apos;s own input. Large 2×2 blocks in the top-left are the most important
              features; every other feature takes a single pixel — the adaptive-resolution, importance-weighted pixel
              allocation behind IDSylox&apos;s CNN.
            </p>
            <p className="text-xs text-muted">
              Research: adaptive-resolution flow-as-image network intrusion detection (NF-UNSW-NB15-v3).
            </p>
          </div>
        </div>
      </Card>

      <div className="flex items-center gap-3">
        <button type="button" onClick={() => { setNotice(null); setConfirming(true) }} className="min-h-11 btn-primary rounded-ctl px-5 font-medium">Save changes</button>
        {notice && <p role="status" className="text-ok-fg">{notice}</p>}
      </div>
      {confirming && (
        <ConfirmPasswordDialog title="Save settings" description="Enter your password to save these changes." confirmLabel="Save changes" onConfirm={save} onClose={() => setConfirming(false)} />
      )}
    </div>
  )
}
