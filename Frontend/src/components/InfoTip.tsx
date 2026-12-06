import { Info } from 'lucide-react'

/**
 * Small "i" hint. Keyboard-focusable; the text shows on hover and on focus, and is also in
 * `title` / aria-label so it works without CSS hover (touch, screen readers).
 */
export function InfoTip({ text, className = '' }: { text: string; className?: string }) {
  return (
    <span className={`group relative inline-flex align-middle ${className}`}>
      <span
        tabIndex={0}
        role="img"
        aria-label={text}
        title={text}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-muted outline-none hover:text-fg focus-visible:text-fg"
      >
        <Info size={14} aria-hidden />
      </span>
      <span
        role="tooltip"
        className="glass-pop pointer-events-none absolute left-1/2 top-full z-30 mt-1 hidden w-64 max-w-[70vw] -translate-x-1/2 p-3 text-left text-xs font-normal normal-case leading-snug tracking-normal text-fg-2 group-focus-within:block group-hover:block"
      >
        {text}
      </span>
    </span>
  )
}
