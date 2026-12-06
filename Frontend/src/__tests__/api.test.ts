import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, buildQuery, request, setUnauthorizedHandler } from '../services/http'
import { ATTACK_CLASSES } from '../types'

// Must equal Backend/models/model_config.json["class_names"] (same order as the model output).
const MODEL_CLASS_NAMES = ['Benign', 'Analysis', 'Backdoor', 'DoS', 'Exploits', 'Fuzzers', 'Generic', 'Reconnaissance', 'Shellcode', 'Worms']

describe('class order', () => {
  it('ATTACK_CLASSES is exactly the model class order', () => {
    expect([...ATTACK_CLASSES]).toEqual(MODEL_CLASS_NAMES)
  })
})

describe('http layer', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('buildQuery skips empty values', () => {
    expect(buildQuery({ page: 2, search: '', ip: undefined, severity: 'high' })).toBe('?page=2&severity=high')
    expect(buildQuery({})).toBe('')
  })

  it('sends cookies and parses JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: 1 }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    expect(await request<{ ok: number }>('/health')).toEqual({ ok: 1 })
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ credentials: 'include', method: 'GET' })
  })

  it('401 triggers the unauthorized handler and throws ApiError', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Not authenticated' }), { status: 401 })))
    await expect(request('/dashboard')).rejects.toMatchObject({ status: 401, message: 'Not authenticated' })
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('skipUnauthorized does not trigger the handler (login/me)', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })))
    await expect(request('/auth/me', { skipUnauthorized: true })).rejects.toBeInstanceOf(ApiError)
    expect(handler).not.toHaveBeenCalled()
  })

  it('204 resolves to undefined', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    expect(await request<void>('/auth/logout', { method: 'POST' })).toBeUndefined()
  })
})
