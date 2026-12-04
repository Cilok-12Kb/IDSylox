import { Eye, EyeOff, KeyRound } from 'lucide-react'
import { useState } from 'react'

interface Props {
  configured: boolean
  value: string
  onChange: (v: string) => void
}

/** Write-only secret input. The parent clears `value` right after sending it to the backend. */
export function ApiKeyField({ configured, value, onChange }: Props) {
  const [reveal, setReveal] = useState(false)
  return (
    <div className="space-y-3">
      <p className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium ${configured ? 'bg-ok-bg text-ok-fg' : 'bg-flagged-bg text-flagged-fg'}`}>
        <KeyRound size={14} aria-hidden />{configured ? 'Key configured on backend' : 'No key configured'}
      </p>
      <div className="relative">
        <input
          type={reveal ? 'text' : 'password'}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete="off"
          spellCheck={false}
          aria-label="Gemini API key"
          placeholder={configured ? '•••••••• (enter a new key to replace)' : 'Paste API key'}
          className="num min-h-11 w-full rounded-ctl border border-line bg-panel px-3 pr-12 text-fg"
        />
        <button type="button" aria-label={reveal ? 'Hide key' : 'Show key'} onClick={() => setReveal((r) => !r)} className="absolute right-0 top-0 flex h-11 w-11 items-center justify-center text-muted">
          {reveal ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />}
        </button>
      </div>
      <p className="text-xs text-muted">The key is sent once to the backend and stored there, encrypted. It is never saved in this browser and is never shown again. Never commit it to the repository.</p>
    </div>
  )
}
