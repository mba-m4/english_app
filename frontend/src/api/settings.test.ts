import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { backupUrl, getSettings, updateSettings } from './settings'

const fetchMock = vi.fn()

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('settings api', () => {
  it('getSettings GETs the settings', async () => {
    const settings = { ai_model: 'claude-haiku-4-5', daily_goal: 20, available_models: [] }
    fetchMock.mockResolvedValue(jsonResponse(settings))

    await expect(getSettings()).resolves.toEqual(settings)

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/settings')
  })

  it('updateSettings PATCHes only the given fields', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}))

    await updateSettings({ daily_goal: 30 })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/settings')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ daily_goal: 30 })
  })

  it('backupUrl points at the backup download', () => {
    expect(new URL(backupUrl()).pathname).toBe('/api/settings/backup')
  })
})
