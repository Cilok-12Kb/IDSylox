export const formatBytes = (n: number): string =>
  n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`

export const formatWhen = (iso: string): string => `${iso.replace('T', ' ').slice(0, 16)} UTC`
