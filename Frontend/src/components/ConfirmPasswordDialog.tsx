import { useState, type FormEvent } from 'react'
import { ApiError } from '../services/http'
import { GlassButton, GlassModal } from './ui'

interface Props {
  title: string
  description: string
  confirmLabel: string
  danger?: boolean
  /** Runs the sensitive request with the typed password. Throwing keeps the dialog open and shows the error. */
  onConfirm: (password: string) => Promise<void>
  onClose: () => void
}

/** "Confirm your password" step shown before a sensitive request is sent. The password is never stored. */
export function ConfirmPasswordDialog({ title, description, confirmLabel, danger = false, onConfirm, onClose }: Props) {
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!password || busy) return
    setBusy(true)
    setError(null)
    try {
      await onConfirm(password)
    } catch (err) {
      setPassword('')
      setError(err instanceof ApiError && err.status === 429 ? 'Too many attempts. Try again in a minute.' : err instanceof Error ? err.message : 'Confirmation failed.')
      setBusy(false)
    }
  }

  return (
    <GlassModal label={title} onClose={onClose} onKeyDown={(e) => e.key === 'Escape' && onClose()}>
      <form onSubmit={(e) => void submit(e)} className="space-y-4 p-5">
        <div>
          <h2 className="t-section">{title}</h2>
          <p className="mt-1 text-sm text-fg-2">{description}</p>
        </div>
        <label className="block space-y-1.5">
          <span className="text-fg-2">Confirm your password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            autoFocus
            className="min-h-11 w-full glass-ctl px-3 text-fg"
          />
        </label>
        {error && <p role="alert" className="text-sm text-sev-critical-fg">{error}</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <GlassButton onClick={onClose}>Cancel</GlassButton>
          <GlassButton type="submit" variant={danger ? 'danger' : 'primary'} disabled={busy || !password}>
            {busy ? 'Confirming…' : confirmLabel}
          </GlassButton>
        </div>
      </form>
    </GlassModal>
  )
}
