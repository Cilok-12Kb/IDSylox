import { getAssistantStatus } from '../services'
import { useAsync } from './useAsync'
import type { AssistantStatus } from '../types'

/** GET /assistant/status once per mount (existing useAsync pattern; no extra data-fetching library). */
export function useAssistantStatus(): { status: AssistantStatus | null; loading: boolean; error: Error | null } {
  const { data, loading, error } = useAsync(getAssistantStatus)
  return { status: data, loading, error }
}
