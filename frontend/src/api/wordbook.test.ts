import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { importWordbook, wordbookExportUrl } from './wordbook'

const fetchMock = vi.fn()

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('wordbook api', () => {
  it('points the export link at the export endpoint', () => {
    expect(new URL(wordbookExportUrl()).pathname).toBe('/api/wordbook/export')
  })

  it('importWordbook POSTs the parsed file as is', async () => {
    const result = { created: 2, skipped: ['疲れた'] }
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify(result), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    const wordbook = { version: 1, entries: [] }

    await expect(importWordbook(wordbook)).resolves.toEqual(result)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/wordbook/import')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(wordbook)
  })
})
