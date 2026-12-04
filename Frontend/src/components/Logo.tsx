import { ShieldCheck } from 'lucide-react'

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="btn-primary flex h-9 w-9 items-center justify-center rounded-ctl">
        <ShieldCheck size={20} aria-hidden />
      </span>
      {!compact && <span className="font-display text-lg font-semibold tracking-tight">IDSylox</span>}
    </div>
  )
}
