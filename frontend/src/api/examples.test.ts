import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { addExample, deleteExample, updateExample } from './examples'

const fetchMock = vi.fn()

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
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

const example = { id: 7, english_sentence: "I'm beat.", japanese_translation: 'へとへと' }

describe('examples api', () => {
  it('addExample POSTs the sentence to the expression', async () => {
    fetchMock.mockResolvedValue(jsonResponse(201, example))

    await expect(
      addExample(101, { english_sentence: "I'm beat.", japanese_translation: 'へとへと' }),
    ).resolves.toEqual(example)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/expressions/101/examples')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({
      english_sentence: "I'm beat.",
      japanese_translation: 'へとへと',
    })
  })

  it('updateExample PATCHes the given fields', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, example))

    await updateExample(7, { japanese_translation: 'へとへと' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/examples/7')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ japanese_translation: 'へとへと' })
  })

  it('deleteExample DELETEs the example', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))

    await expect(deleteExample(7)).resolves.toBeUndefined()

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/examples/7')
    expect(init.method).toBe('DELETE')
  })
})
