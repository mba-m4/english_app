import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { lookUpWord, suggestExpressions } from './ai'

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

  it('suggestExpressions sends the input language when chosen by hand', async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({}), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await suggestExpressions('I went to 渋谷.', 'en')

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      text: 'I went to 渋谷.',
      source_lang: 'en',
    })
  })

  it('lookUpWord POSTs the word to describe', async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ headword: 'reservation' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    expect(await lookUpWord('予約')).toEqual({ headword: 'reservation' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/ai/word')
    expect(JSON.parse(init.body)).toEqual({ text: '予約' })
  })
})
