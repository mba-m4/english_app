import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { suggestExpressions } from './ai'

const fetchMock = vi.fn()

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('ai api', () => {
  it('suggestExpressions POSTs the Japanese or English text', async () => {
    const body = { expressions: [], duplicate_candidates: [], model: 'm', usage: {} }
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    const result = await suggestExpressions('むかつく')

    expect(result).toEqual(body)
    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/ai/suggest')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ text: 'むかつく' })
  })
})
