import type { ChatIntent } from '../types'

export interface QuickAction {
  label: string
  intent: ChatIntent
}

/** Each quick action carries its answer mode; the server never guesses it from the text. */
export const QUICK_ACTIONS: QuickAction[] = [
  { label: 'Jelaskan alert ini', intent: 'explain' },
  { label: 'Langkah mitigasi', intent: 'mitigate' },
  { label: 'Buat laporan insiden', intent: 'explain' },
  { label: 'Apakah ini false positive?', intent: 'false_positive' },
]
