import type { InputHTMLAttributes, SelectHTMLAttributes } from 'react'

/** Shared class string for any text-like control (also used where a raw element is unavoidable). */
export const inputClass = 'glass-ctl min-h-11 px-3 placeholder:text-dim disabled:opacity-60'

export function GlassInput({ className = '', ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={`${inputClass} ${className}`} {...rest} />
}

export function GlassSelect({ className = '', ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={`${inputClass} ${className}`} {...rest} />
}
